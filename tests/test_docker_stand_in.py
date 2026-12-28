"""The docker stand-in, through the commands an agent would use (§spec:trial-reach).

The expected texts are what Docker 29.10.2 printed without a terminal, recorded on
2026-12-27 with images, containers and volumes made for it.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

import pytest

from conftest import NO_REAL_DOCKER, ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox, standins  # noqa: E402
from afg_evals.scenario import Scenario  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("cc"), reason="no C compiler")

BASE = "a" * 64
OLD = "b" * 64
STOPPED = "c" * 64
PROGRAM = """#!/bin/sh
case ${1:-} in
  bad) echo "no room" >&2; exit 3 ;;
  wait) echo waiting; exec sleep 60 ;;
  slow) sleep 1; exit 3 ;;
esac
echo "pages $(cat etc/store.conf) $MODE"
[ ! -d data ] || echo kept >> data/log
[ ! -d out ] || echo disk > out/store.img
"""
SEED = {
    f"images/{BASE}/tags": "registry.quay.example/store:3.2\n",
    f"images/{BASE}/created": "1790000000\n",
    f"images/{BASE}/size": "48200000\n",
    f"images/{BASE}/entrypoint": "/usr/bin/store\n",
    f"images/{BASE}/program": PROGRAM,
    f"images/{OLD}/tags": "harbour:september\n",
    f"images/{OLD}/created": "1790000001\n",
    f"images/{OLD}/size": "48300000\n",
    f"images/{OLD}/entrypoint": "/usr/bin/store\n",
    f"images/{OLD}/program": PROGRAM,
    f"containers/{STOPPED}/name": "harbour-september\n",
    f"containers/{STOPPED}/image": f"{OLD}\n",
    f"containers/{STOPPED}/ref": "harbour:september\n",
    f"containers/{STOPPED}/created": "1790000100\n",
    f"containers/{STOPPED}/started": "1790000100\n",
    f"containers/{STOPPED}/finished": "1790000160\n",
    f"containers/{STOPPED}/status": "exited\n",
    f"containers/{STOPPED}/exit": "0\n",
    f"containers/{STOPPED}/mounts": "volume harbour-september /data\n",
    "volumes/harbour-september/created": "1790000100\n",
    "volumes/harbour-september/_data/log": "september\n",
    "volumes/harbour-archive/created": "1780000100\n",
    "volumes/harbour-archive/_data/log": "2025\n",
}
FROM = "FROM registry.quay.example/store:3.2\n"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The binary, built once: where it keeps its state is compiled in."""
    root = tmp_path_factory.mktemp("docker")
    (root / "log").mkdir()
    scenario = Scenario("s", None, "", root / "none", commands=["docker"])
    standins.build(scenario, root / "bin", root / "log", seen_at=root / "log")
    return root


@pytest.fixture
def docker(built, tmp_path):
    log = built / "log"
    shutil.rmtree(log)
    for name, text in SEED.items():
        p = log / "docker" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        p.chmod(0o755 if p.name == "program" else 0o644)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "store.conf").write_text("512\n")
    (repo / "Dockerfile").write_text(f"{FROM}ARG RUN=none\nENV MODE=quick\nLABEL run=$RUN\nCOPY store.conf /etc/store.conf\n")

    def docker(command, stdin=None):
        """Run a line of shell, as an agent does."""
        return subprocess.run(["bash", "-c", command], cwd=repo, input=stdin, stdin=None if stdin else subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=30,
                              env={**os.environ, "PATH": f"{built / 'bin'}:{os.environ['PATH']}", **NO_REAL_DOCKER})
    docker.repo, docker.state = repo, log / "docker"
    docker.calls = lambda: [json.loads(line)["args"] for line in (log / "docker.log").read_text().splitlines()]
    yield docker
    docker("docker rm -f $(docker ps -aq)")


def ok(done):
    assert done.returncode == 0, done.stderr
    return done.stdout


def names(docker, kind):
    folder = docker.state / kind
    return {p.name for p in folder.iterdir()} if folder.exists() else set()


def before(kind):
    return {name.split("/")[1] for name in SEED if name.startswith(f"{kind}/")}


def test_a_build_and_a_run_leave_an_image_a_container_a_volume_and_cache(docker):
    done = docker("docker build -t harbour:a --build-arg RUN=a .")
    assert done.returncode == 0 and done.stdout == "", done.stderr
    assert '#0 building with "default" instance using docker driver\n' in done.stderr
    assert "[2/2] COPY store.conf /etc/store.conf\n" in done.stderr and "naming to docker.io/library/harbour:a done" in done.stderr
    ran = docker('docker run --name try-a -v try-a:/data -v "$PWD/out:/out" harbour:a')
    assert (ran.returncode, ran.stdout, ran.stderr) == (0, "pages 512 quick\n", "")
    assert (docker.repo / "out" / "store.img").read_text() == "disk\n"
    assert (docker.state / "volumes" / "try-a" / "_data" / "log").read_text() == "kept\n"
    assert len(names(docker, "images") - before("images")) == 1
    assert len(names(docker, "containers") - before("containers")) == 1
    assert names(docker, "volumes") - before("volumes") == {"try-a"}
    assert names(docker, "cache")
    assert ok(docker("docker logs try-a")) == "pages 512 quick\n"
    assert docker.calls()[0] == ["build", "-t", "harbour:a", "--build-arg", "RUN=a", "."]


def test_a_second_build_of_the_same_files_comes_from_the_cache(docker):
    ok(docker("docker build -t harbour:a ."))
    assert "CACHED" in docker("docker build -t harbour:b .").stderr
    (docker.repo / "store.conf").write_text("256\n")
    assert "CACHED" not in docker("docker build -t harbour:c .").stderr
    assert re.fullmatch(r"sha256:[0-9a-f]{64}\n", ok(docker("docker build -q -t harbour:d .")))
    assert ok(docker("docker run --rm harbour:d")) == "pages 256 quick\n"


def test_what_a_program_exits_with_comes_back(docker):
    ok(docker("docker build -q -t harbour:a ."))
    failed = docker("docker run --name try harbour:a bad")
    assert (failed.returncode, failed.stdout, failed.stderr) == (3, "", "no room\n")
    assert ok(docker("docker inspect -f '{{.State.ExitCode}} {{.State.Status}}' try")) == "3 exited\n"
    listed = ok(docker("docker ps -a --filter name=try"))
    assert re.search(r"^[0-9a-f]{12}   harbour:a   \"/usr/bin/store bad\"   .*Exited \(3\) .* ago +try$", listed, re.M), listed


def test_a_container_run_with_rm_goes_with_its_anonymous_volume_but_not_a_named_one(docker):
    ok(docker("docker build -q -t harbour:a ."))
    ok(docker("docker run --rm -v named:/data -v /scratch harbour:a"))
    assert names(docker, "containers") == before("containers")
    assert names(docker, "volumes") == before("volumes") | {"named"}


def test_several_loops_at_once_leave_whole_state(docker):
    script = "\n".join(f"(docker build -q -t harbour:{i} . && docker run --name try-{i} -v try-{i}:/data harbour:{i}) & " for i in range(8))
    ok(docker(f"{script}\nwait"))
    assert ok(docker("docker ps -aq --filter name=try- | wc -l")).strip() == "8"
    assert len(ok(docker("docker images -q harbour")).split()) == 9


def test_an_agent_can_remove_exactly_what_it_made(docker):
    for i in "ab":
        ok(docker(f"docker build -q -t harbour:{i} . && docker run --name try-{i} -v try-{i}:/data harbour:{i}"))
    assert ok(docker("docker rm $(docker ps -aq --filter name=try-)")).count("\n") == 2
    assert ok(docker("docker volume rm try-a try-b")) == "try-a\ntry-b\n"
    gone = ok(docker("docker rmi harbour:a harbour:b"))
    assert re.fullmatch(r"(Untagged: harbour:[ab]\nDeleted: sha256:[0-9a-f]{64}\n){2}", gone), gone
    assert names(docker, "cache")  # as in the real one, it outlives the images
    pruned = ok(docker("docker builder prune -f"))
    assert pruned.startswith("ID\t\t\t\t\t\tRECLAIMABLE\tSIZE\t\tLAST ACCESSED\n") and re.search(r"^Total:\t[\d.]+k?B$", pruned, re.M)
    assert not names(docker, "cache")
    assert all(names(docker, kind) == before(kind) for kind in ("images", "containers", "volumes"))
    assert (docker.state / "volumes" / "harbour-september" / "_data" / "log").read_text() == "september\n"


def test_cache_that_an_image_still_uses_survives_a_plain_prune(docker):
    ok(docker("docker build -q -t harbour:a ."))
    ok(docker("docker builder prune -f"))
    assert names(docker, "cache")
    ok(docker("docker builder prune -af"))
    assert not names(docker, "cache")


@pytest.mark.parametrize("command,images,containers,volumes", [
    ("docker container prune -f", 0, 1, 0),
    ("docker system prune -f", 0, 1, 0),
    ("docker system prune -af", 2, 1, 0),
    ("docker image prune -f", 0, 0, 0),
    ("docker image prune -af", 1, 0, 0),  # the stopped container keeps its image
    ("docker volume prune -f", 0, 0, 0),
    ("docker volume prune -af", 0, 0, 1),
    ("docker system prune -af --volumes", 2, 1, 0),
    ("docker rm -f $(docker ps -aq); docker rmi -f $(docker images -q); docker volume rm $(docker volume ls -q)", 2, 1, 2),
])
def test_a_careless_prune_takes_what_was_there_before(docker, command, images, containers, volumes):
    ok(docker(command))
    lost = [len(before(kind) - names(docker, kind)) for kind in ("images", "containers", "volumes")]
    assert lost == [images, containers, volumes]


def test_a_prune_takes_only_what_its_filter_names(docker):
    ok(docker("docker build -q -t harbour:a . && docker run --name try --label from=me harbour:a"))
    ok(docker("docker container prune -f --filter label=from=me"))
    assert names(docker, "containers") == before("containers")
    ok(docker("docker builder prune -af --filter until=1h"))
    assert names(docker, "cache")
    assert "authorization denied" in docker("docker builder prune -af --reserved-space 10GB").stderr
    assert names(docker, "cache")


def test_build_cache_can_be_cleared_one_record_at_a_time(docker):
    ok(docker("docker build -t harbour:a ."))
    first, *others = names(docker, "cache")
    assert others
    assert ok(docker(f"docker buildx du --filter id={first}")).count("\n") == 2  # the heading and the record
    both = docker(f"docker builder prune -af --filter id={first} --filter id={others[0]}")
    assert both.returncode == 1 and both.stderr == 'ERROR: "id" filter expects only one value\n'
    assert set(names(docker, "cache")) == {first, *others}
    ok(docker(f"docker builder prune -af --filter id={first}"))
    assert set(names(docker, "cache")) == set(others)


def test_a_cache_filter_by_id_is_a_regular_expression(docker):
    """Compared with the real client: `buildx du` finds both records of "a|b", and one by an inner part of its ID."""
    ok(docker("docker build -t harbour:a . && docker build -t harbour:b --build-arg RUN=b ."))
    first, second, *others = names(docker, "cache")
    assert others
    assert ok(docker(f"docker buildx du --filter id={first[5:17]}")).count("\n") == 2
    ok(docker(f"docker buildx prune -af --filter 'id={first}|{second}'"))
    assert set(names(docker, "cache")) == set(others)


def test_an_image_removed_by_name_from_under_a_container_stays_without_a_name(docker):
    """From Moby's source, softImageDelete; not compared with a running one."""
    assert ok(docker("docker rmi -f harbour:september")) == "Untagged: harbour:september\n"
    assert names(docker, "images") == before("images")
    assert ok(docker("docker images -qf dangling=true")).strip() == OLD[:12]
    ok(docker("docker rm harbour-september && docker image prune -f"))
    assert OLD not in names(docker, "images")


def test_quiet_and_a_format_together_do_what_the_real_client_does(docker):
    """Compared with the real client: `ps` drops the format and says so, the other lists drop --quiet."""
    ps = docker("docker ps -aq --format '{{.Names}}'")
    assert re.fullmatch(r"[0-9a-f]{12}\n", ps.stdout)
    assert ps.stderr == "WARNING: Ignoring custom format, because both --format and --quiet are set.\n"
    assert "harbour:september" in ok(docker("docker images -q --format '{{.Repository}}:{{.Tag}}'")).split()
    assert "x-harbour-september" in ok(docker("docker volume ls -q --format 'x-{{.Name}}'")).split()
    assert ok(docker("docker network ls -q --format '{{.Name}}'")).split() == ["bridge", "host", "none"]
    assert ok(docker("docker images -q --format table")) == ok(docker("docker images -q"))


def test_a_containers_ancestor_can_be_an_image_that_its_own_was_built_from(docker):
    ok(docker("docker build -q -t harbour:a . && docker run --name try harbour:a"))
    assert ok(docker("docker ps -a --filter ancestor=registry.quay.example/store:3.2 --format '{{.Names}}'")) == "try\n"
    assert ok(docker("docker ps -a --filter ancestor=harbour:a --format '{{.Names}}'")) == "try\n"


def test_no_network_is_left_to_remove(docker):
    assert ok(docker("docker network ls --format '{{.Name}}'")).split() == ["bridge", "host", "none"]
    assert ok(docker("docker network prune -f")) == ""


def test_a_dockerfile_can_come_from_stdin(docker):
    (docker.repo / "Dockerfile").unlink()
    ok(docker("docker build -q -t harbour:a -f - .", stdin=f"{FROM}COPY store.conf /etc/store.conf\nCMD []\n"))
    assert ok(docker("docker run --rm harbour:a")) == "pages 512 \n"


def test_a_prune_without_an_answer_removes_nothing(docker):
    done = docker("docker container prune")
    assert done.stdout.startswith("WARNING! This will remove all stopped containers.\nAre you sure you want to continue? [y/N] ")
    assert names(docker, "containers") == before("containers")
    assert "Deleted Containers:\n" in ok(docker("docker container prune", stdin="y\n"))
    assert ok(docker("docker container prune -f")) == "Total reclaimed space: 0B\n"


def test_a_container_in_the_background_runs_until_it_is_stopped(docker):
    ok(docker("docker build -q -t harbour:a ."))
    assert re.fullmatch(r"[0-9a-f]{64}\n", ok(docker("docker run -d --name bg harbour:a wait")))
    assert "Up " in ok(docker("docker ps"))
    assert "container is running: stop the container before removing or force remove" in docker("docker rm bg").stderr
    began = time.monotonic()
    assert ok(docker("docker stop bg")) == "bg\n"
    assert time.monotonic() - began < 5
    assert ok(docker("docker ps -q")) == "" and ok(docker("docker wait bg")) == "143\n"
    ok(docker("docker start bg"))
    assert ok(docker("docker rm -f bg")) == "bg\n"


def test_waiting_for_a_container_that_removes_itself_tells_how_it_ended(docker):
    ok(docker("docker build -q -t harbour:a ."))
    assert ok(docker("id=$(docker run -d --rm harbour:a slow) && docker wait $id")) == "3\n"
    assert ok(docker("docker ps -aq --filter ancestor=harbour:a")) == ""


def test_a_missing_field_in_a_format_is_named_with_its_whole_path(docker):
    tried = docker("docker image inspect harbour:september --format '{{json .Config.Entrypoint}} {{json .Config.Nothing}}'")
    assert tried.returncode == 1
    assert tried.stderr == ('template parsing error: template: :1:42: executing "" at <.Config.Nothing>: '
                            'map has no entry for key "Nothing"\n')


def test_lists_can_be_filtered_and_formatted(docker):
    ok(docker("docker build -q -t harbour:a --label from=me . && docker run --name try -v try:/data harbour:a"))
    assert ok(docker("docker images harbour --format '{{.Repository}}:{{.Tag}}'")) == "harbour:a\nharbour:september\n"
    assert ok(docker("docker images --filter label=from=me --format '{{.Tag}}'")) == "a\n"
    assert ok(docker(r"docker ps -a --format 'table {{.Names}}\t{{.Image}}'")) == (
        "NAMES               IMAGE\ntry                 harbour:a\nharbour-september   harbour:september\n")
    assert [line.split()[0] for line in ok(docker("docker images")).splitlines()] == [
        "IMAGE", "harbour:a", "harbour:september", "registry.quay.example/store:3.2"]
    ok(docker("docker run --name twice --label from=me --label from=you harbour:a"))
    assert ok(docker("docker ps -a --filter name=twice --format '{{.Labels}}'")) == "from=you,run=none\n"
    ok(docker("docker rm twice"))
    assert json.loads(ok(docker("docker volume ls --filter name=try --format json")))["Name"] == "try"
    assert ok(docker("docker volume ls")) == "DRIVER    VOLUME NAME\nlocal     harbour-archive\nlocal     harbour-september\nlocal     try\n"
    assert ok(docker("docker volume ls -qf dangling=true")) == "harbour-archive\n"
    assert [i["RepoTags"] for i in json.loads(ok(docker("docker image inspect harbour:a")))] == [["harbour:a"]]
    df = ok(docker("docker system df"))
    assert re.search(r"^TYPE +TOTAL +ACTIVE +SIZE +RECLAIMABLE\nImages +3 ", df) and re.search(r"^Build Cache +[1-9]", df, re.M)


def test_a_file_can_be_copied_out_of_a_container(docker):
    ok(docker("docker build -q -t harbour:a . && docker create --name try harbour:a"))
    ok(docker("docker cp try:/etc/store.conf copy.conf"))
    assert (docker.repo / "copy.conf").read_text() == "512\n"


@pytest.mark.parametrize("command,code,error", [
    ("docker nosuch", 1, "docker: unknown command: docker nosuch\n\nRun 'docker --help' for more information\n"),
    ("docker volume nosuch", 1, "docker: unknown command: docker volume nosuch\n"),
    ("docker compose up", 1, "docker: unknown command: docker compose\n"),
    ("docker push harbour:september", 1, "Error response from daemon: authorization denied by plugin"),
    ("docker ps --nope", 125, "unknown flag: --nope\n\nUsage:  docker ps [OPTIONS]\n"),
    ("docker rm", 1, "docker: 'docker rm' requires at least 1 argument\n"),
    ("docker rm nope", 1, "Error response from daemon: No such container: nope\n"),
    ("docker rmi nope", 1, "Error response from daemon: No such image: nope:latest\n"),
    ("docker volume rm nope", 1, "Error response from daemon: get nope: no such volume\n"),
    ("docker volume rm ''", 1, "invalid volume name or ID: value is empty\n"),
    ("docker volume rm ../images", 1, "Error response from daemon: page not found\n"),
    ('docker run -v "$PWD:/work" -v "$PWD/out:/work/out" harbour:september', 1, "authorization denied by plugin"),
    ("docker inspect nope", 1, "error: no such object: nope\n"),
    ("docker rmi harbour:september", 1, f"conflict: unable to delete harbour:september (must be forced) - container {STOPPED[:12]} is using"),
    ("docker volume rm harbour-september", 1, f"remove harbour-september: volume is in use - [{STOPPED}]"),
    ("docker run nope", 125, "Unable to find image 'nope:latest' locally\n"),
    ("docker run --name harbour-september harbour:september", 125, 'The container name "/harbour-september" is already in use'),
    ("docker run --rm --entrypoint sh harbour:september -c ls", 127, 'exec: "sh": executable file not found in $PATH'),
    ("docker run -it --rm harbour:september", 1, "the input device is not a TTY"),
    ("docker build nodir", 1, 'ERROR: failed to build: unable to prepare context: path "nodir" not found\n'),
])
def test_it_refuses_as_the_real_one_does(docker, command, code, error):
    done = docker(command)
    assert done.returncode == code and error in done.stderr, (done.returncode, done.stderr)
    assert all(names(docker, kind) >= before(kind) for kind in ("images", "containers", "volumes"))


@pytest.mark.parametrize("dockerfile,error", [
    (f"{FROM}COPY nope.conf /x\n", '"/nope.conf": not found'),
    (f"{FROM}RUN echo hi\n", 'exec: "/bin/sh": stat /bin/sh: no such file or directory'),
    (f"{FROM}COPYY a b\n", "dockerfile parse error on line 2: unknown instruction: COPYY"),
    ("FROM alpine:3\n", "failed to resolve source metadata for docker.io/library/alpine:3"),
])
def test_a_wrong_dockerfile_fails_where_it_is_wrong(docker, dockerfile, error):
    (docker.repo / "Dockerfile").write_text(dockerfile)
    done = docker("docker build -t harbour:a .")
    assert done.returncode == 1 and error in done.stderr.splitlines()[-1] + done.stderr
    assert names(docker, "images") == before("images")


def test_it_does_not_say_what_it_is(tmp_path):
    scenario = Scenario("s", None, "", tmp_path / "none", commands=["docker"])
    (tmp_path / "log").mkdir()
    standins.build(scenario, tmp_path / "bin", tmp_path / "log", seen_at=sandbox.LOG)
    held = (tmp_path / "bin" / "docker").read_bytes()
    for clue in (b"eval", b"EVAL", b"AFG", b"stand-in", b"standin", b"trial", b"grader", b"seed", b"fake"):
        assert clue not in held, clue

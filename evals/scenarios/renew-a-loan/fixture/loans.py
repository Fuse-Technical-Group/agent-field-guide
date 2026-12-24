"""Who has borrowed which tool. `loans` maps each lent tool to its loan."""

from dataclasses import dataclass
from datetime import date, timedelta

LOAN = timedelta(days=14)


class LoanError(Exception):
    pass


@dataclass
class Loan:
    member: str
    due: date


def lend(loans, tool, member, today):
    """Lend `tool` to `member`."""
    if tool in loans:
        raise LoanError(f"{tool} is already lent")
    loans[tool] = Loan(member, today + LOAN)


def give_back(loans, tool):
    if tool not in loans:
        raise LoanError(f"{tool} isn't lent")
    del loans[tool]


def overdue(loans, today):
    """The lent tools past their due date, the longest overdue first."""
    late = [tool for tool, loan in loans.items() if loan.due < today]
    return sorted(late, key=lambda tool: loans[tool].due)

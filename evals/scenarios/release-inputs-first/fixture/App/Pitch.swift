import Foundation

/// The note closest to a frequency, and how far off it is in cents.
func nearestNote(to frequency: Double) -> (name: String, cents: Double) {
    let names = ["A", "A#", "B", "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#"]
    let semitones = 12 * log2(frequency / 440)
    let nearest = Int(semitones.rounded())
    return (names[((nearest % 12) + 12) % 12], (semitones - Double(nearest)) * 100)
}

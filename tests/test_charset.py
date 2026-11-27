import pytest

from invoice2iso.sepa.charset import LATIN, is_identifier, is_latin, to_identifier, to_latin


def test_latin_set_is_exactly_the_igs_list():
    # C2PSP IG 2025 V1.0, s.1.4: a-z A-Z 0-9 / - ? : ( ) . , ' + and space
    assert len(LATIN) == 26 + 26 + 10 + 10 + 1
    assert is_latin("Velora Logistics GmbH, Inv. 2026/04-17 (paid?) +1'")
    assert not is_latin("Müller") and not is_latin("a&b") and not is_latin("a_b")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # Greek letters one to one, two letters for theta, chi and psi (EPC217-08 table, Greek rows)
        ("Τεχνική Μεσογείου Α.Ε.", "Techniki Mesogeioy A.E."),
        ("Πληροφορική Αιγαίου Α.Ε.", "Pliroforiki Aigaioy A.E."),
        ("Ψηφιακές Λύσεις Θεσσαλίας", "PSifiakes Lyseis THessalias"),  # the table's capitals
        ("ΧΑΛΚΙΔΑ", "CHALKIDA"),
        # Latin letters lose their marks; letters with no decomposition follow the table
        ("Müller Söhne", "Muller Sohne"),
        ("Straße Ærø Œuvre Łódź Ðuro", "Strase Aro Ouvre Lodz Duro"),
        ("Société Générale du Café", "Societe Generale du Cafe"),
        # sender best practice for urgent special characters (EPC217-08 s.6.2)
        ("Smith & Sons", "Smith + Sons"),
        ("ap@velora.example", "ap(at)velora.example"),
        ("ACME_GmbH", "ACME-GmbH"),
        ("€ 120", "E 120"),
        # the table: ';' becomes ',', a no-break space a space, anything else a full stop
        ("a;b", "a,b"),
        ("1 234", "1 234"),
        ("Rechnung #12 * 3 = 36!", "Rechnung .12 . 3 . 36."),
        ("株式会社", "...."),
    ],
)
def test_to_latin_follows_epc217(text, expected):
    assert to_latin(text) == expected
    assert is_latin(to_latin(text))


def test_identifiers_must_not_start_end_or_double_a_slash():
    # C2PSP IG s.1.4: identifiers are Latin, never start or end with '/', never contain '//'
    assert is_identifier("INV/2026/0042")
    assert not is_identifier("/INV-1")
    assert not is_identifier("INV-1/")
    assert not is_identifier("INV//1")
    assert not is_identifier("INV_1")
    assert not is_identifier("")


def test_to_identifier_repairs_and_truncates():
    assert to_identifier("/ΤΙΜ//2026_001/") == "TIM/2026-001"
    assert to_identifier("x" * 50) == "x" * 35
    assert to_identifier("A" * 34 + "/B") == "A" * 34  # a cut must not leave a trailing slash
    assert is_identifier(to_identifier("//x//y//"))

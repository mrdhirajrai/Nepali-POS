"""CLI output and exit codes for NepaliPOS's offline library commands."""

import pytest

from nepalipos.cli import main


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["format", "125000.5"], "Rs. 1,25,000.50"),
        (["format", "-0.005"], "-Rs. 0.01"),
        (
            ["words", "125000.5"],
            "One Lakh Twenty-Five Thousand Rupees and Fifty Paisa Only",
        ),
        (["vat", "1000"], "VAT 130.00, total 1130.00"),
        (["vat", "1000.05", "--rate", "7.5"], "VAT 75.00, total 1075.05"),
        (["phone", "+977 984-1234567"], "valid, +9779841234567"),
    ],
)
def test_cli_output(argv: list[str], expected: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(argv) == 0
    captured = capsys.readouterr()
    assert captured.out == expected + "\n"
    assert captured.err == ""


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["format", "not-money"], "Invalid amount"),
        (["words", "NaN"], "finite number"),
        (["vat", "-1"], "cannot be negative"),
        (["vat", "10", "--rate", "-1"], "VAT rate cannot be negative"),
        (["format", "1e40"], "too large to calculate"),
    ],
)
def test_cli_invalid_amounts(
    argv: list[str], message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exc:
        main(argv)
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err
    assert "Traceback" not in captured.err


def test_cli_invalid_phone(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["phone", "123"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Expected 10-digit Nepali mobile number" in captured.err


def test_cli_help_lists_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert "{format,words,vat,phone}" in captured.out

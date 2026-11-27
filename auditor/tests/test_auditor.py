from pathlib import Path

from PIL import Image, ImageDraw

from nairavoice_auditor.checks import Severity, run_all, score
from nairavoice_auditor.cli import audit_screen, main
from nairavoice_auditor.contrast import ratio, region_ratio
from nairavoice_auditor.hierarchy import parse_dump

FIXTURE = Path(__file__).parent / "fixtures" / "login.xml"
DENSITY = 2.75


def _issues():
    return run_all(parse_dump(FIXTURE.read_text()), DENSITY)


def test_finds_the_planted_problems() -> None:
    codes = sorted(i.code for i in _issues())
    assert codes == sorted(
        [
            "unlabelled_otp_field",
            "missing_label",  # icon only balance button
            "missing_label",  # custom keypad
            "unreachable_control",  # custom keypad is not focusable
            "small_touch_target",  # 80px button is 29dp
            "image_without_text",  # balance drawn as an image
        ]
    )


def test_labelled_controls_pass() -> None:
    elements = " ".join(i.element for i in _issues())
    assert "sign_in" not in elements
    assert "#phone" not in elements


def test_otp_field_is_blocking() -> None:
    otp = next(i for i in _issues() if i.code == "unlabelled_otp_field")
    assert otp.severity == Severity.HIGH


def test_score() -> None:
    assert score([]) == 100
    assert score(_issues()) == 100 - (15 * 4 + 8 + 3)


def test_contrast_ratio_matches_wcag() -> None:
    assert round(ratio((0, 0, 0), (255, 255, 255)), 1) == 21.0
    assert round(ratio((119, 119, 119), (255, 255, 255)), 1) == 4.5


def test_region_contrast(tmp_path: Path) -> None:
    image = Image.new("RGB", (200, 100), (250, 250, 250))
    ImageDraw.Draw(image).rectangle((20, 30, 180, 70), fill=(200, 200, 200))
    assert region_ratio(image, (0, 0, 200, 100)) < 2


def test_cli_writes_report(tmp_path: Path) -> None:
    shot = tmp_path / "login.png"
    Image.new("RGB", (1080, 2340), (255, 255, 255)).save(shot)
    out = tmp_path / "report.html"
    main(["dump", str(FIXTURE), "--screenshot", str(shot), "--name", "Bank A", "--out", str(out)])
    html = out.read_text()
    assert "Accessibility audit: Bank A" in html
    assert "unlabelled otp field" in html
    assert "data:image/png;base64," in html


def test_audit_screen_without_screenshot() -> None:
    result = audit_screen("Login", FIXTURE.read_text(), DENSITY, None)
    assert result.score < 50

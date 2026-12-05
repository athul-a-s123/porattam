"""Tests for face cropping, circular alpha masking, and preset generation."""

from pathlib import Path

from PIL import Image

from customization.face_crop import (
    crop_face_to_avatar,
    detect_face_center,
    generate_stylized_face_png,
    process_and_save_face,
)
from customization.face_upload import delete_face_file


def test_detect_face_center_without_cv2(tmp_path: Path, monkeypatch):
    sample = tmp_path / "img.png"
    Image.new("RGB", (120, 120), (140, 110, 90)).save(sample)
    monkeypatch.setattr("customization.face_crop.cv2", None)
    assert detect_face_center(sample) == (0.5, 0.45, 1.15)


def test_crop_face_to_avatar_creates_transparent_corners():
    src = Image.new("RGB", (300, 240), (180, 120, 90))
    avatar = crop_face_to_avatar(src, center_norm=(0.5, 0.5), zoom=1.4, output_size=128)
    assert avatar.size == (128, 128)
    assert avatar.mode == "RGBA"
    # Corner pixel should be transparent (masked background)
    assert avatar.getpixel((0, 0))[3] == 0
    # Center pixel should be opaque
    assert avatar.getpixel((64, 64))[3] == 255


def test_process_and_delete_face(tmp_path: Path):
    raw_photo = tmp_path / "sample_raw.png"
    Image.new("RGB", (200, 200), (120, 140, 160)).save(raw_photo)

    saved_path = process_and_save_face(raw_photo, dest_name="pytest_user")
    try:
        assert saved_path.exists()
        with Image.open(saved_path) as out:
            assert out.size == (128, 128)
            assert out.mode == "RGBA"
    finally:
        assert delete_face_file(str(saved_path)) is True
        assert not saved_path.exists()


def test_generate_stylized_face_png():
    path = generate_stylized_face_png("pytest_preset")
    try:
        assert path.exists()
        with Image.open(path) as img:
            assert img.size == (128, 128)
    finally:
        delete_face_file(str(path))


def test_mini_militia_modular_avatar_builder(tmp_path: Path, monkeypatch):
    from customization.avatar_builder import (
        HAIR_STYLES,
        AvatarStyle,
        render_mini_militia_head_png,
    )

    monkeypatch.setattr("customization.avatar_builder.CHARACTERS_DIR", tmp_path)
    for h_idx in range(len(HAIR_STYLES)):
        style = AvatarStyle(head_idx=h_idx % 5, hair_idx=h_idx, mustache_idx=2, beard_idx=1, hair_color_idx=3)
        out = render_mini_militia_head_png(style, f"mm_test_{h_idx}", output_size=128)
        assert out.exists()
        with Image.open(out) as im:
            assert im.size == (128, 128)
            assert im.mode == "RGBA"


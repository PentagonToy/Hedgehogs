from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pytest

import hedgehogs as hdg


def test_default_style_uses_science_single_column():
    hdg.set_style()
    assert tuple(plt.rcParams["figure.figsize"]) == hdg.figsize("science", "single")
    assert plt.rcParams["font.size"] == 10.5
    assert plt.rcParams["axes.labelsize"] == 10.5
    assert plt.rcParams["xtick.labelsize"] == 9.5
    assert plt.rcParams["legend.fontsize"] == 9.5
    assert plt.rcParams["lines.markersize"] == pytest.approx(16 ** 0.5)
    assert plt.rcParams["axes.linewidth"] == 1.4
    assert plt.rcParams["xtick.major.width"] == 1.05
    assert plt.rcParams["lines.linewidth"] == 1.1
    assert plt.rcParams["axes.xmargin"] == 0.05
    assert plt.rcParams["axes.ymargin"] == 0.05
    hdg.reset_style()


def test_custom_style_can_opt_in_to_width_scaling():
    hdg.set_style(base_fontsize=10.0, figsize=(6.0, 4.0), scale_on_setup=True)
    assert plt.rcParams["font.size"] == 10.0
    frame_width = plt.rcParams["axes.linewidth"]
    hdg.set_style(base_fontsize=10.0, figsize=(3.0, 2.0), scale_on_setup=True)
    assert plt.rcParams["font.size"] < 10.0
    assert plt.rcParams["axes.linewidth"] == frame_width
    hdg.reset_style()


def test_style_accepts_explicit_subplot_margins():
    hdg.set_style(subplot_margins={'left': .3})
    try:
        assert plt.rcParams['figure.subplot.left'] == pytest.approx(.3)
    finally:
        hdg.reset_style()


def test_markers_follow_typography_without_becoming_too_small():
    hdg.set_style(base_fontsize=12.0, scale_on_setup=False)
    assert plt.rcParams["lines.markersize"] == pytest.approx(12 * 16 ** 0.5 / 10.5)
    hdg.set_style(base_fontsize=3.0, scale_on_setup=False)
    assert plt.rcParams["lines.markersize"] == 2.5
    hdg.reset_style()


def test_default_margin_keeps_boundary_markers_inside_axes():
    hdg.set_style()
    fig, ax = plt.subplots()
    line, = ax.plot([0.0, 1.0], [0.0, 1.0], marker="o")
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    marker_bounds = line.get_window_extent(renderer)
    axes_bounds = ax.get_window_extent(renderer)
    assert marker_bounds.x0 >= axes_bounds.x0
    assert marker_bounds.y0 >= axes_bounds.y0
    assert marker_bounds.x1 <= axes_bounds.x1
    assert marker_bounds.y1 <= axes_bounds.y1
    plt.close(fig)
    hdg.reset_style()


@pytest.mark.parametrize("journal", ["nature", "science", "ieee", "aps"])
def test_journal_dimensions_are_geometry_only(journal):
    hdg.set_style(figsize=hdg.figsize(journal, "single"))
    single_fontsize = plt.rcParams["font.size"]
    hdg.set_style(figsize=hdg.figsize(journal, "double"))
    assert plt.rcParams["font.size"] == single_fontsize
    assert hdg.figsize(journal, "double")[0] > hdg.figsize(journal, "single")[0]
    hdg.reset_style()


@pytest.mark.parametrize('options', [('unknown', 'single'), ('science', 'triple')])
def test_journal_dimensions_reject_unknown_selections(options):
    with pytest.raises(ValueError):
        hdg.figsize(*options)


def test_save_supports_multiple_formats(tmp_path):
    fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 0])
    outputs = hdg.plots.save(tmp_path / "figure", fig=fig, formats=("png", "pdf", "svg"))
    assert outputs == tuple(Path(tmp_path / f"figure.{suffix}") for suffix in ("png", "pdf", "svg"))
    assert all(output.stat().st_size > 0 for output in outputs)
    plt.close(fig)


def test_science_dimensions_with_native_subplots():
    assert hdg.figsize("science") == (2.24, 2.20)
    fig, _ = plt.subplots(figsize=hdg.figsize("science", "double"))
    assert tuple(fig.get_size_inches()) == (4.76, 3.40)
    plt.close(fig)


@pytest.mark.parametrize(("filename", "signature"), [("figure.png", b"\x89PNG\r\n\x1a\n"), ("figure.PDF", b"%PDF-")])
def test_save_infers_format_and_retains_filename(tmp_path, filename, signature):
    fig, ax = plt.subplots()
    ax.plot([0, 1], [1, 0])
    target = tmp_path / "nested" / filename
    try:
        assert hdg.plots.save(target, fig=fig, close=True) == (target,)
        assert target.read_bytes().startswith(signature)
        assert list(target.parent.iterdir()) == [target]
        assert not plt.fignum_exists(fig.number)
    finally:
        plt.close(fig)


def test_save_keeps_default_stem_formats(tmp_path):
    fig, _ = plt.subplots()
    try:
        outputs = hdg.plots.save(tmp_path / "figure", fig=fig)
        assert outputs == (tmp_path / "figure.pdf", tmp_path / "figure.png")
        assert outputs[0].read_bytes().startswith(b"%PDF-")
        assert outputs[1].read_bytes().startswith(b"\x89PNG")
    finally:
        plt.close(fig)


@pytest.mark.parametrize("options", [{"formats": ("pdf",)}, {"formats": "pdf"}, {"formats": ()}, {"format": "png"}])
def test_save_rejects_ambiguous_format_before_finishing(tmp_path, options):
    fig, _ = plt.subplots()
    try:
        with pytest.raises(ValueError):
            hdg.plots.save(tmp_path / "nested" / "figure.pdf", fig=fig, **options)
        assert not (tmp_path / "nested").exists()
        assert not getattr(fig, "_hedgehogs_finished", False)
    finally:
        plt.close(fig)


def test_save_accepts_a_format_string(tmp_path):
    fig, _ = plt.subplots()
    try:
        outputs = hdg.plots.save(tmp_path / "figure", fig=fig, formats="pdf")
        assert outputs == (tmp_path / "figure.pdf",)
        assert outputs[0].read_bytes().startswith(b"%PDF-")
    finally:
        plt.close(fig)


def test_save_uses_current_figure_and_does_not_create_empty_figures(tmp_path):
    plt.close('all')
    with pytest.raises(ValueError, match='No current figure'):
        hdg.plots.save(tmp_path / 'empty.pdf')
    assert not plt.get_fignums()
    first, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    second, _ = plt.subplots()
    plt.figure(first.number)
    assert hdg.plots.save(tmp_path / 'current.pdf', close=True) == (tmp_path / 'current.pdf',)
    assert not plt.fignum_exists(first.number)
    assert plt.fignum_exists(second.number)
    plt.close(second)

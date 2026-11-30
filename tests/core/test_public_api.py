import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.ticker import AutoMinorLocator
import pytest

import hedgehogs as hdg


def test_public_api():
    expected = [
        "EPS", "Palette", "get_palette", "build_color_map", "build_style_map",
        "register_palette", "save_palette", "load_palette", "set_style",
        "reset_style", "figsize", "figures", "plots", "Table", "Progress",
        "echo", "rule", "info",
    ]

    missing = [name for name in expected if not hasattr(hdg, name)]

    assert not missing
    assert not hasattr(hdg, "fixed_frame")
    assert not hasattr(hdg, "TableMaker")
    assert not hasattr(hdg, "ProgressBar")


def test_plotting_api():
    hdg.set_style()

    palette = hdg.get_palette()

    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1], color=palette[0])

    hdg.plots.minor_ticks(ax=ax)
    hdg.plots.grid(ax=ax)
    labels = hdg.plots.label(ax=ax)
    assert len(labels) == 1 and labels[0].axes is ax

    plt.close(fig)
    hdg.reset_style()


def test_table_api():
    table = hdg.Table(
        title="Test",
        columns=["Name", "Value"],
        mode="static",
    )

    table.add_row("alpha", 1)

    assert table.data == [["alpha", "1"]]


def test_progress_api():
    progress = hdg.Progress(total=2, desc="Test")

    progress.update()
    progress.update()
    progress.finish()

    assert progress.n == 2


def test_specialised_plots_have_one_public_namespace():
    assert callable(hdg.plots.legend)
    assert callable(hdg.plots.decision_regions)
    assert callable(hdg.plots.tree)
    assert callable(hdg.plots.pairplot)
    assert not hasattr(hdg, "plot_tree")
    assert not hasattr(hdg, "pairplot")
    assert not hasattr(hdg, "export_figure")
    assert callable(hdg.plots.save)


def test_progress_and_table_have_no_duplicate_top_level_helpers():
    assert not hasattr(hdg, "track")
    assert not hasattr(hdg, "sleep")
    assert not hasattr(hdg, "table")
    assert not hasattr(hdg, "progress")


def test_public_introspection_is_clean_and_describes_new_interfaces():
    import inspect
    import pydoc
    assert {name for name in dir(hdg) if not name.startswith('_')} == set(hdg.__all__)
    assert dir(hdg.plots) == sorted(hdg.plots.__all__)
    signature = inspect.signature(hdg.plots.save)
    assert signature.parameters['fig'].default is None
    assert 'current pyplot figure' in pydoc.render_doc(hdg.plots.save)
    assert 'formatted table rows' in pydoc.render_doc(hdg.Table.to_dataframe)


def test_public_plot_helpers_have_one_name_and_path():
    assert set(hdg.figures.__all__) == {'align'}
    for name in ('annotate_panels', 'style_colorbar', 'apply_grid', 'enable_minor_ticks'):
        assert not hasattr(hdg.figures, name)
        assert not hasattr(hdg.plots, name)
    for name in ('grid', 'minor_ticks', 'square', 'label'):
        assert callable(getattr(hdg.plots, name))
        assert not hasattr(hdg.figures, name)


def test_grid_and_minor_ticks_respect_selected_axis_and_scale():
    fig, (ax, current) = plt.subplots(1, 2)
    try:
        ax.set_xscale('log')
        x_locator = ax.xaxis.get_minor_locator()
        y_locator = ax.yaxis.get_minor_locator()
        hdg.plots.grid(ax=ax, axis='y')
        assert all(line.get_visible() for line in ax.get_ygridlines())
        assert not any(line.get_visible() for line in ax.get_xgridlines())
        hdg.plots.minor_ticks(ax=ax, axis='x')
        assert ax.xaxis.get_minor_locator() is x_locator
        assert ax.yaxis.get_minor_locator() is y_locator
        hdg.plots.minor_ticks(ax=ax)
        assert ax.xaxis.get_minor_locator() is x_locator
        assert isinstance(ax.yaxis.get_minor_locator(), AutoMinorLocator)
        assert not isinstance(current.yaxis.get_minor_locator(), AutoMinorLocator)
        with pytest.raises(ValueError, match='axis'):
            hdg.plots.minor_ticks(ax=ax, axis='z')
    finally:
        plt.close(fig)


def test_cross_figure_alignment_has_one_public_namespace():
    assert callable(hdg.figures.align)
    assert 'align' in dir(hdg.figures)
    assert not hasattr(hdg.plots, 'align')
    assert not hasattr(hdg, 'align')

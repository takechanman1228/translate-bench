"""Draw docs/overall.svg, the Overall score of every system that has one (needs the `figures` extra: matplotlib).

    python -m pip install -e '.[figures]'
    python -m translate_bench.export.figures

One bar per system, highest first, each system as "Name (Developer)" with its coverage below 18 directions. The
chart only: no title, finding or footnote inside the image. A white background reads the same on GitHub's light
and dark pages.
"""

import argparse
import sys
from pathlib import Path

from translate_bench import overall, schema

OUT = Path("docs") / "overall.svg"
LOCAL, CLOUD = "#2a78d6", "#eb6834"  # categorical slots validated for colour-vision deficiency on white
INK, INK2, MUTED, AXIS = "#0b0b0b", "#52514e", "#6f6d67", "#c3c2b7"
# Names too long for an axis label, shortened as the leaderboard shortens them.
SHORT_NAMES = {
    "Apple Intelligence on-device model (Foundation Models)": "Apple Foundation Models",
    "Apple Intelligence on-device model (Foundation Models, permissive guardrails)":
        "Apple Foundation Models, permissive guardrails",
}


def tint(color, share):
    """`color` mixed with white: an opaque lighter shade."""
    rgb = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(255 - share * (255 - c)):02x}" for c in rgb)


def label(system, coverage):
    """Name (Developer), without a parenthesis already in the name; DeepL API alone; "(16/18)" below 18."""
    name = SHORT_NAMES.get(system["name"], system["name"].replace(" (on-device)", ""))
    text = name if system["developer"] == "DeepL" else f"{name} ({system['developer']})"
    n = len(schema.DIRECTIONS)
    return text + (f" ({coverage}/{n})" if coverage < n else "")


def setup():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "font.size": 8.5,
        "svg.fonttype": "none",
        "svg.hashsalt": "translate-bench",
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8,
        "xtick.color": MUTED, "ytick.color": INK2, "xtick.labelsize": 8, "ytick.labelsize": 8,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "legend.frameon": False,
    })
    return plt


def draw(root, plt, path):
    data = schema.read_json(root / overall.PATH)["systems"]
    systems = {s["id"]: s for s in schema.read_json(root / schema.REGISTRY)["systems"]}
    rows = list(reversed(overall.ranked({"systems": data})))
    fig, ax = plt.subplots(figsize=(7.2, 0.22 * len(rows) + 0.8))
    for y, sid in enumerate(rows):
        color = LOCAL if systems[sid]["kind"] == "local" else CLOUD
        value = data[sid]["overall"]
        ax.barh([y], [100], height=0.66, color=tint(color, 0.14), linewidth=0, zorder=1)
        ax.barh([y], [value], height=0.66, color=color, linewidth=0, zorder=2)
        ax.annotate(f"{value:.1f}", (100, y), xytext=(5, 0), textcoords="offset points", va="center", ha="left",
                    fontsize=7.6, color=INK, annotation_clip=False)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([label(systems[s], data[s]["coverage"]) for s in rows])
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.tick_params(axis="both", length=0)
    ax.tick_params(axis="x", pad=4)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    handles = [plt.Line2D([], [], marker="s", color=c, linestyle="none", markersize=6, label=k)
               for k, c in (("Local", LOCAL), ("Cloud", CLOUD))]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=8, handletextpad=0.3,
              borderaxespad=0.2, labelcolor=INK2)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, format="svg", bbox_inches="tight", pad_inches=0.15, metadata={"Date": None, "Creator": None})
    plt.close(fig)
    # Matplotlib leaves spaces before line breaks in SVG paths.
    path.write_text("".join(line.rstrip() + "\n" for line in path.read_text(encoding="utf-8").splitlines()),
                    encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, help="the translate-bench checkout (default: found from here)")
    parser.add_argument("--out", type=Path, help=f"output file (default: {OUT} in the checkout)")
    args = parser.parse_args(argv)
    root = schema.find_root(args.root)
    try:
        plt = setup()
    except ImportError:
        print("figures: matplotlib is missing; install the extra with  python -m pip install -e '.[figures]'",
              file=sys.stderr)
        return 2
    path = args.out or root / OUT
    draw(root, plt, path)
    print(f"wrote {path.relative_to(root) if path.is_relative_to(root) else path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

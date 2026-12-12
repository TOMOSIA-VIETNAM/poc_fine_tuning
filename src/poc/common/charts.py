"""Style biểu đồ dùng chung (palette dataviz đã validate, số kiểu Việt Nam)."""
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"


def vn(n: float, decimals: int = 0) -> str:
    """Định dạng số kiểu Việt Nam: 10841.5 → "10.841,5"."""
    return f"{n:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def style(ax, title, xlabel=None, ylabel=None):
    """Áp style chung cho một trục: tiêu đề căn trái, bỏ viền trên/phải, chữ trục màu xám."""
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=INK2, fontsize=9)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)

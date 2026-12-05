# central color palette, font definitions, and ttk theme styling for the desktop gui

from tkinter import ttk


class AppTheme:
    """encapsulates visual styling constants and applies a clean modern ttk theme."""

    # attributes (palette)
    BG_APP = "#F1F5F9"
    BG_CARD = "#FFFFFF"
    BG_HEADER = "#0F172A"
    BG_SUBTLE = "#F8FAFC"
    BORDER = "#CBD5E1"

    TEXT_PRIMARY = "#0F172A"
    TEXT_SECONDARY = "#475569"
    TEXT_LIGHT = "#F8FAFC"

    ACCENT = "#2563EB"
    ACCENT_HOVER = "#1D4ED8"
    SUCCESS = "#15803D"
    SUCCESS_BG = "#DCFCE7"
    DANGER = "#B91C1C"
    DANGER_BG = "#FEE2E2"
    WARNING = "#B45309"
    WARNING_BG = "#FEF3C7"

    FONT_FAMILY = "Helvetica"

    # methods
    @classmethod
    def apply(cls, root):
        """configure ttk styles on the root window."""
        style = ttk.Style(root)
        available_themes = style.theme_names()
        if "clam" in available_themes:
            style.theme_use("clam")

        root.configure(bg=cls.BG_APP)

        style.configure(
            ".",
            background=cls.BG_APP,
            foreground=cls.TEXT_PRIMARY,
            font=(cls.FONT_FAMILY, 10),
        )
        style.configure("TFrame", background=cls.BG_APP)
        style.configure("Card.TFrame", background=cls.BG_CARD, relief="flat")
        style.configure(
            "Card.TLabelframe",
            background=cls.BG_CARD,
            bordercolor=cls.BORDER,
            relief="solid",
            borderwidth=1,
        )
        style.configure(
            "Card.TLabelframe.Label",
            background=cls.BG_CARD,
            foreground=cls.TEXT_PRIMARY,
            font=(cls.FONT_FAMILY, 10, "bold"),
        )

        style.configure(
            "Title.TLabel",
            background=cls.BG_HEADER,
            foreground=cls.TEXT_LIGHT,
            font=(cls.FONT_FAMILY, 14, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=cls.BG_HEADER,
            foreground="#CBD5E1",
            font=(cls.FONT_FAMILY, 9),
        )
        style.configure(
            "CardTitle.TLabel",
            background=cls.BG_CARD,
            foreground=cls.TEXT_SECONDARY,
            font=(cls.FONT_FAMILY, 9, "bold"),
        )
        style.configure(
            "KpiValue.TLabel",
            background=cls.BG_CARD,
            foreground=cls.TEXT_PRIMARY,
            font=(cls.FONT_FAMILY, 15, "bold"),
        )
        style.configure(
            "CardText.TLabel",
            background=cls.BG_CARD,
            foreground=cls.TEXT_PRIMARY,
            font=(cls.FONT_FAMILY, 10),
        )
        style.configure(
            "Muted.TLabel",
            background=cls.BG_CARD,
            foreground=cls.TEXT_SECONDARY,
            font=(cls.FONT_FAMILY, 9),
        )

        style.configure(
            "Primary.TButton",
            background=cls.ACCENT,
            foreground="white",
            font=(cls.FONT_FAMILY, 10, "bold"),
            padding=(12, 6),
            borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", cls.ACCENT_HOVER), ("disabled", "#94A3B8")],
            foreground=[("disabled", "#E2E8F0")],
        )

        style.configure(
            "Secondary.TButton",
            background="#E2E8F0",
            foreground=cls.TEXT_PRIMARY,
            font=(cls.FONT_FAMILY, 10),
            padding=(10, 5),
            borderwidth=0,
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#CBD5E1"), ("disabled", "#F1F5F9")],
            foreground=[("disabled", "#94A3B8")],
        )

        style.configure(
            "TNotebook",
            background=cls.BG_APP,
            borderwidth=0,
        )
        style.configure(
            "TNotebook.Tab",
            background="#E2E8F0",
            foreground=cls.TEXT_SECONDARY,
            padding=(16, 8),
            font=(cls.FONT_FAMILY, 10, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", cls.BG_CARD)],
            foreground=[("selected", cls.ACCENT)],
        )

        style.configure(
            "Treeview",
            background=cls.BG_CARD,
            fieldbackground=cls.BG_CARD,
            foreground=cls.TEXT_PRIMARY,
            rowheight=24,
            font=(cls.FONT_FAMILY, 9),
        )
        style.configure(
            "Treeview.Heading",
            background="#E2E8F0",
            foreground=cls.TEXT_PRIMARY,
            font=(cls.FONT_FAMILY, 9, "bold"),
            padding=(6, 4),
        )
        style.map(
            "Treeview",
            background=[("selected", "#DBEAFE")],
            foreground=[("selected", cls.TEXT_PRIMARY)],
        )

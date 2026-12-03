"""The four color palettes offered on the configuration page.

Each palette sets the page background, text colors, card surfaces and an ordered list
of tile gradients. Tiles and bars take gradients in order, wrapping around.
White text sits on every tile gradient, so keep them dark enough for contrast.
"""

PALETTES = {
    "midnight": {
        "name": "Midnight",
        "description": "Deep navy with bright, colorful tiles",
        "scheme": "dark",
        "bg_top": "#1e293b",
        "bg_bottom": "#0b1120",
        "text": "#f8fafc",
        "muted": "#94a3b8",
        "surface": "rgba(30, 41, 59, 0.72)",
        "surface_border": "rgba(255, 255, 255, 0.14)",
        "accent": "#38bdf8",
        "accent_text": "#090d16",
        "highlight": "#fbbf24",
        "tiles": [
            ["#3b82f6", "#6366f1"],
            ["#ec4899", "#e11d48"],
            ["#8b5cf6", "#7c3aed"],
            ["#06b6d4", "#0284c7"],
            ["#10b981", "#059669"],
            ["#f59e0b", "#ea580c"],
        ],
    },
    "sunrise": {
        "name": "Sunrise",
        "description": "Warm cream background with coral and orange tiles",
        "scheme": "light",
        "bg_top": "#fff7ed",
        "bg_bottom": "#fde3cc",
        "text": "#1f2937",
        "muted": "#6b7280",
        "surface": "rgba(255, 255, 255, 0.86)",
        "surface_border": "rgba(31, 41, 55, 0.14)",
        "accent": "#c2410c",
        "accent_text": "#ffffff",
        "highlight": "#b45309",
        "tiles": [
            ["#f97316", "#ea580c"],
            ["#e11d48", "#be123c"],
            ["#0d9488", "#0f766e"],
            ["#db2777", "#9d174d"],
            ["#7c3aed", "#6d28d9"],
            ["#b45309", "#92400e"],
        ],
    },
    "forest": {
        "name": "Forest",
        "description": "Dark green with leafy greens, teals and gold",
        "scheme": "dark",
        "bg_top": "#1f3a2e",
        "bg_bottom": "#0b1a12",
        "text": "#f0fdf4",
        "muted": "#a3b8a9",
        "surface": "rgba(31, 58, 46, 0.72)",
        "surface_border": "rgba(255, 255, 255, 0.14)",
        "accent": "#4ade80",
        "accent_text": "#052e16",
        "highlight": "#facc15",
        "tiles": [
            ["#16a34a", "#15803d"],
            ["#0d9488", "#0f766e"],
            ["#b45309", "#92400e"],
            ["#65a30d", "#4d7c0f"],
            ["#0891b2", "#0e7490"],
            ["#c2410c", "#9a3412"],
        ],
    },
    "berry": {
        "name": "Berry",
        "description": "Plum purple with pink, violet and teal tiles",
        "scheme": "dark",
        "bg_top": "#3b1d4a",
        "bg_bottom": "#140a1c",
        "text": "#fdf4ff",
        "muted": "#c4a7d0",
        "surface": "rgba(59, 29, 74, 0.72)",
        "surface_border": "rgba(255, 255, 255, 0.14)",
        "accent": "#e879f9",
        "accent_text": "#2e1065",
        "highlight": "#fde047",
        "tiles": [
            ["#a855f7", "#7e22ce"],
            ["#ec4899", "#be185d"],
            ["#6366f1", "#4338ca"],
            ["#14b8a6", "#0f766e"],
            ["#f43f5e", "#be123c"],
            ["#d97706", "#b45309"],
        ],
    },
}

DEFAULT_PALETTE = "midnight"

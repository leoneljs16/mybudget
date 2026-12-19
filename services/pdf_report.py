"""Écriture PDF minimale, sans dépendance externe (rapports MyBudget)."""

A4_WIDTH = 595.28
A4_HEIGHT = 841.89

# Palette PDF (RGB 0..1)
PDF_NAVY = (0.043, 0.106, 0.227)
PDF_EMERALD = (0.000, 0.659, 0.420)
PDF_TEXT = (0.08, 0.12, 0.18)
PDF_MUTED = (0.45, 0.50, 0.58)
PDF_LIGHT = (0.955, 0.965, 0.980)
PDF_BORDER = (0.86, 0.88, 0.92)
PDF_RED = (0.898, 0.282, 0.302)
PDF_WHITE = (1.0, 1.0, 1.0)


def _pdf_text(value):
    text = str(value)
    replacements = {
        "\u202f": " ", "\u00a0": " ", "\u2019": "'", "•": "-",
        "\u2013": "-", "\u2014": "-", "\u2192": "->", "…": "...",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    try:
        return text.encode("cp1252", "replace").decode("latin-1")
    except Exception:
        return text.encode("ascii", "replace").decode("ascii")


def _escape(text):
    return _pdf_text(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _num(value):
    return f"{value:.3f}".rstrip("0").rstrip(".") if abs(value) < 1 else f"{value:.3f}"


class SimplePDF:
    """Générateur PDF basique : texte Helvetica, rectangles, lignes."""

    def __init__(self, width=A4_WIDTH, height=A4_HEIGHT):
        self.width = width
        self.height = height
        self.pages = []
        self.new_page()

    @property
    def _ops(self):
        return self.pages[-1]

    def new_page(self):
        self.pages.append([])

    def fill_color(self, color):
        r, g, b = color
        self._ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg")

    def stroke_color(self, color):
        r, g, b = color
        self._ops.append(f"{r:.3f} {g:.3f} {b:.3f} RG")

    def text(self, x, y, value, size=10, bold=False, color=PDF_TEXT):
        safe = _escape(value)
        font = "F2" if bold else "F1"
        r, g, b = color
        self._ops.append(
            f"BT /{font} {size:.2f} Tf {r:.3f} {g:.3f} {b:.3f} rg "
            f"1 0 0 1 {x:.2f} {y:.2f} Tm ({safe}) Tj ET"
        )

    def rect(self, x, y, width, height, fill=None, stroke=None, line_width=0.5):
        ops = []
        if fill is not None:
            r, g, b = fill
            ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke is not None:
            r, g, b = stroke
            ops.append(f"{r:.3f} {g:.3f} {b:.3f} RG {line_width:.2f} w")
        ops.append(f"{x:.2f} {y:.2f} {width:.2f} {height:.2f} re")
        if fill is not None and stroke is not None:
            ops.append("B")
        elif fill is not None:
            ops.append("f")
        else:
            ops.append("S")
        self._ops.append(" ".join(ops))

    def line(self, x1, y1, x2, y2, color=PDF_BORDER, width=0.5):
        r, g, b = color
        self._ops.append(
            f"{r:.3f} {g:.3f} {b:.3f} RG {width:.2f} w "
            f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S"
        )

    def save(self, path):
        page_count = len(self.pages)
        objects = {}
        objects[1] = "<< /Type /Catalog /Pages 2 0 R >>"
        kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(page_count))
        objects[2] = f"<< /Type /Pages /Kids [{kids}] /Count {page_count} >>"
        objects[3] = (
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            "/Encoding /WinAnsiEncoding >>"
        )
        objects[4] = (
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold "
            "/Encoding /WinAnsiEncoding >>"
        )
        for index, ops in enumerate(self.pages):
            stream = "\n".join(ops).encode("latin-1", "replace")
            page_id = 5 + 2 * index
            content_id = page_id + 1
            objects[page_id] = (
                f"<< /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {self.width:.2f} {self.height:.2f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            )
            objects[content_id] = (
                f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
                + stream
                + b"\nendstream"
            )
        max_id = 4 + 2 * page_count
        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = {}
        for object_id in range(1, max_id + 1):
            offsets[object_id] = len(output)
            body = objects[object_id]
            output += f"{object_id} 0 obj\n".encode("latin-1")
            if isinstance(body, bytes):
                output += body
            else:
                output += body.encode("latin-1")
            output += b"\nendobj\n"
        xref_offset = len(output)
        output += f"xref\n0 {max_id + 1}\n".encode("latin-1")
        output += b"0000000000 65535 f \n"
        for object_id in range(1, max_id + 1):
            output += f"{offsets[object_id]:010d} 00000 n \n".encode("latin-1")
        output += (
            f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("latin-1")
        with open(path, "wb") as handle:
            handle.write(output)
        return path


def _approx_width(text, size):
    return len(_pdf_text(text)) * size * 0.52


def _fit_text(text, width, size):
    value = _pdf_text(text)
    max_chars = max(1, int(width / (size * 0.52)))
    if len(value) <= max_chars:
        return value
    if max_chars <= 1:
        return value[:1]
    return value[: max_chars - 1] + "…"


class ReportBuilder:
    """Mise en page de rapports PDF avec en-tête, tableaux et pagination."""

    def __init__(self, title, subtitle="", footer="MyBudget"):
        self.doc = SimplePDF()
        self.title = title
        self.subtitle = subtitle
        self.footer = footer
        self.left = 42.0
        self.right = self.doc.width - 42.0
        self.bottom = 56.0
        self.top = self.doc.height - 50.0
        self.page_no = 0
        self.y = self.top
        self._new_page()

    def _new_page(self):
        if self.page_no > 0:
            self.doc.new_page()
        self.page_no += 1
        self._draw_header()
        self._draw_footer()
        self.y = self.top - (62 if self.page_no == 1 else 26)

    def _draw_header(self):
        width = self.doc.width
        height = self.doc.height
        self.doc.rect(0, height - 74, width, 74, fill=PDF_NAVY)
        self.doc.rect(0, height - 78, width, 4, fill=PDF_EMERALD)
        self.doc.text(self.left, height - 26, "MyBudget", 10, bold=True, color=PDF_WHITE)
        self.doc.text(self.left, height - 54, self.title, 18, bold=True, color=PDF_WHITE)
        if self.subtitle:
            self.doc.text(
                self.right - 190, height - 48, _fit_text(self.subtitle, 190, 9),
                9, color=(0.78, 0.84, 0.93),
            )

    def _draw_footer(self):
        self.doc.text(
            self.left, 30, _fit_text(f"MyBudget - {self.footer}", 330, 8),
            8, color=PDF_MUTED,
        )
        self.doc.text(self.right - 36, 30, f"Page {self.page_no}", 8, color=PDF_MUTED)

    def ensure(self, height):
        if self.y - height < self.bottom:
            self._new_page()

    def gap(self, height):
        self.y -= height

    def heading(self, text):
        self.ensure(42)
        self.y -= 8
        self.doc.text(self.left, self.y, text, 12.5, bold=True, color=PDF_NAVY)
        self.y -= 5
        self.doc.line(self.left, self.y, self.right, self.y, color=PDF_EMERALD, width=1.2)
        self.y -= 16

    def paragraph(self, text, size=9.5, color=PDF_TEXT, bold=False):
        self.ensure(size + 8)
        self.doc.text(self.left, self.y, _fit_text(text, self.right - self.left, size),
                      size, bold=bold, color=color)
        self.y -= size + 6

    def key_values(self, rows, label_size=9.5, value_size=9.5):
        for label, value, *rest in rows:
            color = rest[0] if rest else PDF_TEXT
            self.ensure(18)
            self.doc.text(self.left, self.y, _fit_text(label, 300, label_size), label_size)
            width = _approx_width(value, value_size)
            x = self.right - width
            self.doc.text(max(self.left + 200, x), self.y, value, value_size,
                          bold=True, color=color)
            self.y -= 4
            self.doc.line(self.left, self.y, self.right, self.y, color=PDF_BORDER, width=0.4)
            self.y -= 12

    def table(self, headers, rows, widths=None, align_right=None, font_size=8.6):
        total_width = self.right - self.left
        if not widths:
            widths = [total_width / len(headers)] * len(headers)
        scale = total_width / sum(widths)
        widths = [w * scale for w in widths]
        align_right = align_right or [False] * len(headers)

        def draw_header():
            self.ensure(24)
            self.doc.rect(self.left, self.y - 5, total_width, 20, fill=PDF_LIGHT)
            x = self.left
            for i, header in enumerate(headers):
                self.doc.text(x + 4, self.y, _fit_text(header, widths[i] - 8, font_size),
                              font_size, bold=True, color=PDF_NAVY)
                x += widths[i]
            self.y -= 12
            self.doc.line(self.left, self.y, self.right, self.y, color=PDF_BORDER, width=0.7)
            self.y -= 12

        draw_header()
        if not rows:
            self.paragraph("Aucune donnée sur la période.", size=9, color=PDF_MUTED)
            return
        for row in rows:
            if self.y - 15 < self.bottom:
                self._new_page()
                draw_header()
            x = self.left
            for i, cell in enumerate(row):
                value = _fit_text(str(cell), widths[i] - 8, font_size)
                if align_right[i]:
                    x_text = x + widths[i] - 4 - _approx_width(value, font_size)
                else:
                    x_text = x + 4
                self.doc.text(x_text, self.y, value, font_size, color=PDF_TEXT)
                x += widths[i]
            self.y -= 4
            self.doc.line(self.left, self.y, self.right, self.y, color=PDF_BORDER, width=0.3)
            self.y -= 11

    def save(self, path):
        return self.doc.save(path)

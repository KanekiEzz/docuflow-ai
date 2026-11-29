import re

HEADER_TOKENS = {
    "description",
    "item",
    "qty",
    "quantity",
    "um",
    "uom",
    "no",
    "number",
    "unit",
    "price",
    "net",
    "gross",
    "worth",
    "vat",
    "tax",
    "amount",
    "rate",
    "discount",
    "hsn",
    "code",
    "incl",
    "including",
    "total",
}


def _line_item_header_text(text: str) -> str:
    lines = text.splitlines()

    description_index = next(
        (
            index
            for index, line in enumerate(lines)
            if "description" in line.lower().split()
        ),
        None,
    )

    if description_index is None:
        return ""

    header_lines = []

    for line in lines[description_index : description_index + 15]:
        normalized = line.lower().strip()

        if re.fullmatch(r"\d+\.?", normalized):
            break

        normalized = re.sub(r"\([^)]*\)", " ", normalized)
        tokens = re.findall(r"[a-z]+", normalized)

        if not tokens or not set(tokens).issubset(HEADER_TOKENS):
            break

        header_lines.append(" ".join(tokens))

    return " ".join(header_lines)


def has_explicit_line_item_net_column(text: str) -> bool:
    header_text = _line_item_header_text(text)

    return "net worth" in header_text or "net amount" in header_text


def has_explicit_line_item_gross_column(text: str) -> bool:
    header_text = _line_item_header_text(text)

    return "gross worth" in header_text or "gross amount" in header_text

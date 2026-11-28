import re
from decimal import Decimal, InvalidOperation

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


def extract_explicit_single_line_total(text: str) -> Decimal | None:
    """Extract a line total only when its source column is explicit."""

    lines = text.splitlines()

    line_total_index = next(
        (
            index
            for index, line in enumerate(lines)
            if re.fullmatch(
                r"\s*LINE\s+TOTAL(?:\s*\([A-Z]{3}\))?\s*",
                line,
                re.IGNORECASE,
            )
        ),
        None,
    )

    if line_total_index is None:
        return None

    subtotal_index = next(
        (
            index
            for index, line in enumerate(
                lines[line_total_index + 1 :], start=line_total_index + 1
            )
            if re.match(r"^\s*Subtotal\b", line, re.IGNORECASE)
        ),
        None,
    )

    if subtotal_index is None:
        return None

    table_lines = lines[line_total_index + 1 : subtotal_index]

    # Only accept decimal monetary values; ignore quantities and percentages.
    amount_pattern = re.compile(
        r"(?<![\w.])([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)\.\d{2})(?![\w.%])"
    )

    amounts = []

    for line in table_lines:
        for match in amount_pattern.findall(line):
            try:
                amounts.append(Decimal(match.replace(",", "")))
            except InvalidOperation:
                return None

    if not amounts:
        return None

    # In the extracted single-item table, LINE TOTAL is the final monetary value.
    return amounts[-1]

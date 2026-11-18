def column_letter(index: int) -> str:
    """
    Spreadsheet column letter of a zero based index: 0 is A, 25 is Z, 26 is AA, 702 is AAA.

    Replaces xlrd.colname, which stops at two letters and loaded xlrd in every process.
    """
    letters = []
    while index >= 0:
        letters.append(chr(ord("A") + index % 26))
        index = index // 26 - 1
    return "".join(reversed(letters))

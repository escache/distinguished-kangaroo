# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: 100 TKeys/s Computing Power
# Conversation ID: 67898fd4-7ef8-8004-8656-2f454e7df076
# Created: 2025-01-16T23:01:40.645936+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1846--100-tkeys-s-computing-power--67898fd4-7ef8-8004-8656-2f454e7df076/016.py  SHA256: de4a08a19a1e19df1fb31f6d406be74d41e2c2c9d5d5da05993a3b801d25ceb7
from typing import List

def generate_difference_table(values: List[int]) -> List[List[int]]:
    """
    Generate a difference table where each row contains the following:
    1. Value at index `i`
    2. The difference between the value at index `i` and the value at index `i-1`
    3. The square of the difference
    """
    table = []
    
    for i in range(1, len(values)):
        difference = values[i] - values[i - 1]
        square = difference ** 2
        table.append([values[i], difference, square])
    
    return table


def format_table(values: List[int], table: List[List[int]]) -> str:
    """
    Format the difference table into a nicely aligned string representation.
    """
    # Define headers for the table
    headers = ["Row", "Column", "Difference", "Square"]
    
    # Dynamically calculate the maximum width for each column
    col_widths = [max(len(str(value)) for value in col) for col in zip(*([headers] + table))]
    col_widths = [max(6, width) for width in col_widths]  # Minimum width for readability
    
    # Prepare the formatted result as a list of strings
    result = []

    # Add header row
    header_row = "│ " + " │ ".join(f"{header:<{col_widths[i]}}" for i, header in enumerate(headers)) + " │"
    result.append(header_row)

    # Add separator
    separator = "├" + "┼".join(["─" * col_widths[i] for i in range(len(headers))]) + "┤"
    result.append(separator)

    # Add data rows
    for i, row in enumerate(table):
        row_data = [
            f"{i + 1:<{col_widths[0]}}",  # Row number
            f"{i + 1:<{col_widths[1]}}",  # Column number (same as row number in this case)
            f"{row[1]:<{col_widths[2]}}" if len(row) > 1 else "",  # Difference column
            f"{row[2]:<{col_widths[3]}}" if len(row) > 2 else ""   # Square column
        ]
        result.append("│ " + " │ ".join(row_data) + " │")

    return "\n".join(result)


# Example usage:
values = [5, 10, 15, 20, 25]  # Example data
table = generate_difference_table(values)
formatted_table = format_table(values, table)  # Format the result into a table

# Print the formatted table
print(formatted_table)

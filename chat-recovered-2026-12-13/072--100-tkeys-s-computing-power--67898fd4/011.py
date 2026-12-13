# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: 100 TKeys/s Computing Power
# Conversation ID: 67898fd4-7ef8-8004-8656-2f454e7df076
# Created: 2025-01-16T23:01:40.645936+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1846--100-tkeys-s-computing-power--67898fd4-7ef8-8004-8656-2f454e7df076/018.py  SHA256: f524446554b7c2be1e46b2619e89709624149e7267ae7b06ea51b5a04cab6f59
from typing import List

def generate_difference_table(values: List[int]) -> List[List[int]]:
    """
    Recursively generate a difference table where each row contains:
    1. Value at index `i`
    2. The difference between the value at index `i` and the value at index `i-1`
    3. The square of the difference
    """
    table = []
    
    # Recursive function to compute differences and squares
    def compute_differences(vals):
        if len(vals) < 2:
            return
        
        diff_row = []
        for i in range(1, len(vals)):
            difference = vals[i] - vals[i - 1]
            square = difference ** 2
            diff_row.append((vals[i], difference, square))
        
        table.append(diff_row)
        next_vals = [row[1] for row in diff_row]
        
        if all(x == 0 for x in next_vals):
            return
        else:
            compute_differences(next_vals)  # Recursive call

    compute_differences(values)
    
    return table


def format_table(values: List[int], table: List[List[int]]) -> str:
    """
    Format the difference table into a nicely aligned string representation.
    """
    # Define headers for the table
    headers = ["Row", "Value", "Difference", "Square"]
    
    # Flatten the table into one list for easier formatting
    flat_table = [item for sublist in table for item in sublist]
    
    # Dynamically calculate the maximum width for each column
    col_widths = [max(len(str(value)) for value in col) for col in zip(*([headers] + flat_table))]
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
    for i, row in enumerate(flat_table):
        row_data = [
            f"{i + 1:<{col_widths[0]}}",  # Row number
            f"{row[0]:<{col_widths[1]}}",  # Value
            f"{row[1]:<{col_widths[2]}}",  # Difference
            f"{row[2]:<{col_widths[3]}}"   # Square
        ]
        result.append("│ " + " │ ".join(row_data) + " │")

    return "\n.join(result)


# Example usage
values = [5, 10, 20, 40]  # Input values
table = generate_difference_table(values)
formatted_table = format_table(values, table)

# Print the formatted table
print(formatted_table)

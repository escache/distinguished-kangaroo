# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: 100 TKeys/s Computing Power
# Conversation ID: 67898fd4-7ef8-8004-8656-2f454e7df076
# Created: 2025-01-16T23:01:40.645936+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1846--100-tkeys-s-computing-power--67898fd4-7ef8-8004-8656-2f454e7df076/014.py  SHA256: ab84b16d54725f061389fcfa9a05e0276040a5f3fe68dcef34ff3532b5438326
from typing import List

def generate_difference_table(values: List[int]) -> List[List[int]]:
    """
    Generate a difference table for the given list of values.
    Each row contains the value, its difference from the previous value, and the square of the difference.
    """
    table = []
    
    for i in range(1, len(values)):
        difference = values[i] - values[i - 1]
        square = difference ** 2
        table.append([values[i], difference, square])
    
    return table


def format_table(values: List[int], table: List[List[int]]) -> str:
    """
    Format the difference table as a string with proper alignment and grid borders.
    """
    # Calculate column widths dynamically
    col_widths = [6, 8, 10, 25]  # Initial column widths
    max_columns = max(len(row) for row in table)  # Find the max number of columns in the table
    
    # Ensure the columns are correctly sized
    for i in range(2, max_columns):
        col_widths.append(max(col_widths[i-1], 10))  # Ensuring every additional column is at least 10 width

    # Format table with dynamic width
    result = []
    
    # Define headers, assuming they are consistent
    headers = ["Row", "Column", "Difference", "Square"]
    result.append("│ " + " │ ".join(f"{header:<{col_widths[i]}}" for i, header in enumerate(headers)) + " │")
    result.append("├" + "┼".join(["─" * col_widths[i] for i in range(len(headers))]) + "┤")
    
    # Iterate through the table to format the values
    for i, row in enumerate(table):
        # Ensure we only access valid indices for each row
        row_values = [
            f"{i + 1:<{col_widths[0]}}",  # Row number
            f"{i + 1:<{col_widths[1]}}",  # Column number (same as row in this case)
            f"{row[1]:<{col_widths[2]}}" if len(row) > 1 else "",  # Difference column
            f"{row[2]:<{col_widths[3]}}" if len(row) > 2 else ""   # Square column
        ]
        
        result.append("│ " + " │ ".join(row_values) + " │")

    return "\n".join(result)


# Example usage:
values = [5, 10, 15, 20, 25]  # Example data
table = generate_difference_table(values)
formatted_table = format_table(values, table)  # Format the result into a table

# Print the formatted table
print(formatted_table)

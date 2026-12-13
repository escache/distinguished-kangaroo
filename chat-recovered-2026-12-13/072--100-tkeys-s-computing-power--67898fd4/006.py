# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: 100 TKeys/s Computing Power
# Conversation ID: 67898fd4-7ef8-8004-8656-2f454e7df076
# Created: 2025-01-16T23:01:40.645936+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1846--100-tkeys-s-computing-power--67898fd4-7ef8-8004-8656-2f454e7df076/010.py  SHA256: 4b4a7a23a7f4da5051b0c60f8a0c5d2df55c5313b551dfcae8e828fe8bbdf239
import math
from typing import List

def is_perfect_square(num: int) -> bool:
    """
    Returns True if the number is a perfect square, False otherwise.
    """
    return int(math.sqrt(num)) ** 2 == num

def find_squares_and_diff(values: List[int]) -> List[List[int]]:
    """
    Find differences and recursively search for squares.
    """
    table = []
    # Initial row with constants
    table.append(values)
    
    # Function to compute the next differences and recursively find squares
    def compute_differences(values: List[int], depth: int) -> List[int]:
        # If only one value remains, return as is
        if len(values) <= 1:
            return [0]
        
        # Calculate the differences for the current list of values
        diffs = [abs(values[i+1] - values[i]) for i in range(len(values)-1)]
        
        # Check for squares and subtract if possible
        if is_perfect_square(diffs[0]):
            # Find the largest square to subtract
            square_root = int(math.sqrt(diffs[0]))
            diffs[0] -= square_root ** 2  # Subtract the square from the first difference
        
        # Recursively compute the next set of differences
        if len(diffs) > 1:
            return [diffs[0]] + compute_differences(diffs, depth + 1)
        return diffs

    # Start the recursive process for differences
    new_diffs = compute_differences(values, 1)
    
    # Add the computed differences to the table
    table.append(new_diffs)
    
    # Keep recursing until no more squares are found or the differences become zero
    while new_diffs != [0] and any(is_perfect_square(d) for d in new_diffs):
        new_diffs = compute_differences(new_diffs, len(table))
        table.append(new_diffs)
    
    return table

def format_table(values: List[int], table: List[List[int]]) -> str:
    """
    Format the difference table as a string with proper alignment and grid borders.
    """
    # Define table headers and borders
    headers = ["Index", "Constant", "1st Diff", "Power of 2 Decomposition"]
    for i in range(2, len(table[0])):
        headers.append(f"{i}nd Diff" if i == 2 
                      else f"{i}rd Diff" if i == 3 
                      else f"{i}th Diff")
    
    # Calculate column widths based on content
    col_widths = [6, 8, 10, 25]  # Initial column widths
    for i in range(1, len(table)):
        # Calculate max column widths for each column dynamically
        col_widths[0] = max(col_widths[0], len(str(i+1)))
        col_widths[1] = max(col_widths[1], len(f"0x{values[i]:x}"))
        for j in range(2, len(table[0])):
            if j < len(table[i]):  # Check if index exists
                col_widths[j] = max(col_widths[j], len(str(abs(table[i][j]))))
    
    # Format header and row separator
    result = ["┌" + "┬".join("─" * w for w in col_widths) + "┐"]
    result.append("│ " + " │ ".join(f"{header:<{col_widths[i]}}" for i, header in enumerate(headers)) + " │")
    result.append("├" + "┼".join("─" * w for w in col_widths) + "┤")
    
    for i in range(len(values)):
        row = [f"│ {i+1:<{col_widths[0]}}"]
        row.append(f" 0x{values[i]:x} ".rjust(col_widths[1]))
        
        # Add differences
        for j in range(2, len(table[0])):
            if j < len(table[i]):  # Ensure we're not accessing an out-of-bounds index
                row.append(f" {table[i][j]:<{col_widths[j]}} ")
            else:
                row.append(" " * col_widths[j])  # Empty spaces for missing columns
        
        result.append("│".join(row) + "│")
    
    result.append("└" + "┴".join("─" * w for w in col_widths) + "┘")
    return "\n".join(result)

# Example usage
values = [200, 150, 110, 80, 60]  # Example values
table = find_squares_and_diff(values)  # Find differences recursively
formatted_table = format_table(values, table)  # Format the result into a table

print(formatted_table)  # Display the table

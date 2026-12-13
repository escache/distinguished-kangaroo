# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: 100 TKeys/s Computing Power
# Conversation ID: 67898fd4-7ef8-8004-8656-2f454e7df076
# Created: 2025-01-16T23:01:40.645936+00:00  Concepts: BIP39/32/44 derivation; Bitcoin puzzles; Kangaroo/BSGS/Pollard; secp256k1 arithmetic
# Export path: scripts/1846--100-tkeys-s-computing-power--67898fd4-7ef8-8004-8656-2f454e7df076/006.py  SHA256: 7fc64fdd6502320093101e6338721afe2601be88f85596eed1a28a096b1746f4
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
            col_widths[j] = max(col_widths[j], len(str(abs(table[i][j]))))
    
    # Format header and row separator
    result = ["┌" + "┬".join("─" * w for w in col_widths) + "┐"]
    result.append("│ " + " │ ".join(f"{header:<{col_widths[i]}}" for i, header in enumerate(headers)) + " │")
    result.append("├" + "┼".join("─" * w for w in col_widths) + "┤")
    
    for i in range(len(values)):
        row = [f"│ {i+1:<{col_widths[0]}}"]
        row.append(f" 0x{values[i]:x} ".rjust(col_widths[1]))
        
        # Add differences
        for j in range(1, len(table[0])):
            row.append(f" {table[i][j]:<{col_widths[j]}} ")
        
        result.append("│".join(row) + "│")
    
    result.append("└" + "┴".join("─" * w for w in col_widths) + "┘")
    return "\n".join(result)

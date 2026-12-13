# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: Bitcoin TX 120 Significance
# Conversation ID: 974d7b7e-beef-4e86-9d60-debacf3f7386
# Created: 2024-07-15T09:06:04.225596+00:00  Concepts: Bitcoin puzzles
# Export path: scripts/1532--bitcoin-tx-120-significance--974d7b7e-beef-4e86-9d60-debacf3f7386/016.py  SHA256: 711fcebad8c2febf328ecdfa2938e0b3eeadd9dc144eab338b48128be7555a92
def validate_binary_string(binary_string):
    # Check if the string is 256 bits long and contains only '0' and '1'
    is_length_valid = len(binary_string) == 256
    is_content_valid = all(char in '01' for char in binary_string)
    return is_length_valid and is_content_valid, is_length_valid, is_content_valid

def get_next_binary_string(current_string):
    # Convert the current binary string to an integer
    current_integer = int(current_string, 2)
    
    # Increment the integer by 1
    next_integer = current_integer + 1
    
    # Convert the next integer back to a binary string, and pad with zeros to maintain the length
    next_binary_string = bin(next_integer)[2:].zfill(256)
    
    return next_binary_string

def validate_generated_strings(current_string, num_strings=30):
    valid_strings = []
    last_valid_string = current_string

    for _ in range(num_strings):
        next_string = get_next_binary_string(last_valid_string)
        is_valid, _, _ = validate_binary_string(next_string)
        
        if is_valid:
            valid_strings.append(next_string)
            last_valid_string = next_string
        else:
            break

    return valid_strings

def process_strings(input_file, output_file):
    with open(input_file, 'r') as infile, open(output_file, 'w') as outfile:
        for line in infile:
            binary_string = line.strip()
            
            is_valid, is_length_valid, is_content_valid = validate_binary_string(binary_string)
            
            if is_valid:
                outfile.write(f"Current string: {binary_string}\n")

                # Generate the next 30 valid strings
                valid_strings = validate_generated_strings(binary_string, num_strings=30)
                for idx, next_string in enumerate(valid_strings):
                    outfile.write(f"Next string {idx + 1}: {next_string}\n")
                
                outfile.write("\n")
            else:
                outfile.write(f"Invalid string: {binary_string}\n")
                if not is_length_valid:
                    outfile.write(f"Reason: Invalid length. Length is {len(binary_string)}, expected 256.\n")
                if not is_content_valid:
                    outfile.write("Reason: Invalid content. String contains characters other than '0' and '1'.\n")
                outfile.write("\n")

if __name__ == "__main__":
    # Define the input and output file paths
    input_file = 'input_strings.txt'  # Replace with your input file path
    output_file = 'output_strings.txt'  # Replace with your desired output file path

    # Process the strings
    process_strings(input_file, output_file)

import re
import json
from pathlib import Path

# Regular expression to match YouTube Channel IDs (starts with 'UC' and followed by 22 alphanumeric characters or underscores)
CHANNEL_ID_REGEX = re.compile(r"\bUC[a-zA-Z0-9_-]{22}\b")

def extract_channel_ids(text: str) -> list[str]:
    seen = set()
    ids = []
    blank_lines = 0
    duplicate_ids = 0
    duplicates = {}  # Dictionary to keep track of duplicates and their counts and line numbers
    total_lines = 0
    blank_line_numbers = []  # To keep track of blank line numbers

    lines = text.splitlines()

    for idx, line in enumerate(lines):
        total_lines += 1
        if not line.strip():  # Check for empty line
            blank_lines += 1
            blank_line_numbers.append(idx + 1)  # Add line number (1-based index)
            continue
        
        # Find all valid channel IDs in the line
        matches = CHANNEL_ID_REGEX.findall(line)
        for cid in matches:
            if cid not in seen:
                seen.add(cid)
                ids.append(cid)
            else:
                duplicate_ids += 1
                if cid not in duplicates:
                    duplicates[cid] = {
                        "count": 2,  # Starting count from 2 since it's a duplicate
                        "lines": [idx + 1]  # Store line number (1-based index)
                    }
                else:
                    duplicates[cid]["count"] += 1  # Increment the duplicate count
                    duplicates[cid]["lines"].append(idx + 1)  # Append line number

    return ids, blank_lines, duplicate_ids, total_lines, len(ids), duplicates, blank_line_numbers

def main():
    input_file = Path("channels.txt")           # Your original file with raw input
    output_file = Path("channels_output.json")  # Output file for the result (JSON)

    if not input_file.exists():
        # If the input file doesn't exist, create it and add a helpful message
        print("channels.txt file not found. Creating an empty file.")
        input_file.write_text("Please provide YouTube channel IDs in this file.", encoding="utf-8")
        print("An empty channels.txt file has been created. Please add YouTube channel IDs to the file and run the script again.")
        return  # Exit gracefully without raising an error

    raw_text = input_file.read_text(encoding="utf-8", errors="ignore")

    # Extract channel IDs and additional statistics
    channel_ids, blank_lines, duplicate_ids, total_input_lines, total_valid_ids, duplicates, blank_line_numbers = extract_channel_ids(raw_text)

    # Build the JSON dictionary with each channel ID mapped to the value '1'
    output_dict = {cid: 1 for cid in channel_ids}

    # Convert the dictionary to a formatted JSON string
    json_output = json.dumps(output_dict, indent=2, ensure_ascii=False)
    output_file.write_text(json_output, encoding="utf-8")

    # Create JSON for blank lines report
    blank_lines_report = {
        "blank_lines_count": blank_lines,
        "blank_line_numbers": blank_line_numbers
    }
    Path("blank_lines_report.json").write_text(json.dumps(blank_lines_report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Create JSON for duplicate IDs report with line numbers and counts
    duplicates_report = {}
    for cid, data in duplicates.items():
        duplicates_report[cid] = {
            "count": data["count"],
            "lines": data["lines"]
        }

    Path("duplicates_report.json").write_text(json.dumps(duplicates_report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Create a separate JSON for final result (unique channel IDs)
    Path("final_result.json").write_text(json.dumps(output_dict, indent=2, ensure_ascii=False), encoding="utf-8")

    # Print the final result
    print(f"✅ Done! Output saved in: {output_file}")
    print(f"Blank Lines Report saved in: blank_lines_report.json")
    print(f"Duplicate Channel IDs Report saved in: duplicates_report.json")
    print(f"Final unique channel IDs saved in: final_result.json")
    print(f"\nStats Report:")
    print(f"- Blank lines removed: {blank_lines}")
    print(f"- Duplicate channel IDs removed: {duplicate_ids}")
    print(f"- Total lines in input: {total_input_lines}")
    print(f"- Total valid unique channel IDs found: {total_valid_ids}")
    
    # Detailed report for duplicates
    if duplicates:
        print("\nDuplicate IDs Report:")
        for cid, data in duplicates.items():
            print(f"- Channel ID '{cid}' was repeated {data['count']} times on lines: {', '.join(map(str, data['lines']))}")
    else:
        print("\nNo duplicates found.")

if __name__ == "__main__":
    main()

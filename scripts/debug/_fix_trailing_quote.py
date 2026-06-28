# Fix trailing quote in JS
with open(r'C:\Users\25714\Desktop\项目\wanweigang-kb\app\static\index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Find the pattern: .join(', ') + ' followed by newline
idx = html.find(".join(', ') + '")
if idx >= 0:
    line_end = html.find('\n', idx)
    line = html[idx:line_end]
    print('Found at pos', idx)
    print('Line ends with:', repr(line[-30:]))
    
    # Remove trailing ' that opens an unclosed string
    if line.rstrip().endswith("'"):
        # Find the exact position of the last '
        last_quote = line.rstrip().rfind("'")
        pos_to_fix = idx + last_quote
        # Remove this character
        html = html[:pos_to_fix] + ' ' + html[pos_to_fix+1:]
        print('Fixed trailing quote at pos', pos_to_fix)
        
        with open(r'C:\Users\25714\Desktop\项目\wanweigang-kb\app\static\index.html', 'w', encoding='utf-8') as f:
            f.write(html)
        print('File saved')
    else:
        print('No trailing quote found, checking full line...')
else:
    print('Pattern not found, searching for alternative...')
    # Try to find the function directly
    idx2 = html.find('addSelectionAsConcept')
    if idx2 >= 0:
        print('Found addSelectionAsConcept at', idx2)
        ctx = html[idx2:idx2+500]
        print(ctx[:500])

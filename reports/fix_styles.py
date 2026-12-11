content = open(r's:\Phisgaurd Project\reports\build_synopsis.py', 'r', encoding='utf-8').read()
content = content.replace(".style = 'Table Grid'", ".style = 'Normal Table'")
open(r's:\Phisgaurd Project\reports\build_synopsis.py', 'w', encoding='utf-8').write(content)
print('Fixed all Table Grid references')

import os

base = r"C:\Users\WELCOME\Desktop\DataAnalysis_Projects\sql-analytics-portfolio"

# Move generate_data.py from sql\ to src\
src_path = os.path.join(base, "src", "generate_data.py")
sql_wrong = os.path.join(base, "sql", "generate_data.py")

if os.path.exists(sql_wrong) and not os.path.exists(src_path):
    os.rename(sql_wrong, src_path)
    print(f"Moved generate_data.py to src/")
elif os.path.exists(src_path):
    print("generate_data.py already in src/")

# Verify structure
for folder in ["src", "sql", "data", "outputs", "notebooks"]:
    path = os.path.join(base, folder)
    exists = os.path.exists(path)
    print(f"  {folder}/  {'OK' if exists else 'MISSING'}")
    if exists:
        files = os.listdir(path)
        for f in files:
            print(f"    - {f}")
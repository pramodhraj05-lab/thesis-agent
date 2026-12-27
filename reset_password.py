import getpass
import hashlib
import sys
import tomllib

name = (sys.argv[1] if len(sys.argv) > 1 else input("Username: ")).strip().lower()

try:
    with open("users.toml", "rb") as f:
        all_users = tomllib.load(f).get("users", {})
except FileNotFoundError:
    all_users = {}

password = getpass.getpass("New password: ")
if len(password) < 6:
    sys.exit("Password must be at least 6 characters")
if password != getpass.getpass("Type it again: "):
    sys.exit("The two passwords do not match")

all_users[name] = hashlib.sha256(password.encode()).hexdigest()
with open("users.toml", "w") as f:
    f.write("[users]\n" + "".join(f'{user} = "{hashed}"\n' for user, hashed in all_users.items()))
print(f"Password saved for {name}")

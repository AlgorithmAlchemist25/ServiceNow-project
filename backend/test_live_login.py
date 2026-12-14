
import json
from getpass import getpass
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE_URL = "https://uniguide-backend-gujw.onrender.com"

accounts = [
    ("Student", "test.student@uniguide.local"),
    ("Staff", "test.staff@uniguide.local"),
    ("Admin", "demo.admin@uniguide.local"),
]

for role, email in accounts:
    print(f"\nTesting {role}: {email}")
    password = getpass("Enter password: ")

    data = json.dumps({
        "identifier": email,
        "password": password
    }).encode("utf-8")

    request = Request(
        BASE_URL + "/api/auth/login",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urlopen(request, timeout=60) as response:
            result = json.loads(response.read())
            token = result["access_token"]

        profile_request = Request(
            BASE_URL + "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
            method="GET"
        )

        with urlopen(profile_request, timeout=60) as response:
            profile = json.loads(response.read())

        print("LOGIN SUCCESS")
        print("Authenticated role:", profile["role"])
        print("Name:", profile["full_name"])

    except HTTPError as error:
        print("LOGIN FAILED:", error.code)
        print(error.read().decode("utf-8"))

    except Exception as error:
        print("ERROR:", str(error))

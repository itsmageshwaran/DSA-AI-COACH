import requests

BASE_URL = "http://127.0.0.1:8000/api/v1"

def run_tests():
    print("Testing health...")
    resp = requests.get(f"{BASE_URL}/health")
    assert resp.status_code == 200, resp.text
    print("Health OK")

    print("Testing auth...")
    # Get token
    data = {
        "username": "demo@kalvium.com",
        "password": "DemoPassword123!"
    }
    resp = requests.post(f"{BASE_URL}/auth/login", data=data)
    if resp.status_code != 200:
        print("Auth failed:", resp.json())
        return
    token = resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print("Auth OK")

    print("Testing modules retrieval...")
    resp = requests.get(f"{BASE_URL}/modules", headers=headers)
    assert resp.status_code == 200, resp.text
    modules = resp.json()
    print(f"Modules OK ({len(modules)})")

    if modules:
        module_id = modules[0]["id"]
        print("Testing lessons retrieval...")
        resp = requests.get(f"{BASE_URL}/modules/{module_id}/lessons", headers=headers)
        if resp.status_code == 200:
            lessons = resp.json()
            print(f"Lessons OK ({len(lessons)})")
        else:
            print(f"Lessons fetch failed for module {module_id}")
    
    print("Testing exercises retrieval...")
    resp = requests.get(f"{BASE_URL}/exercises", headers=headers)
    assert resp.status_code == 200, resp.text
    exercises = resp.json()
    print(f"Exercises OK ({len(exercises)})")

    print("Testing progress retrieval...")
    resp = requests.get(f"{BASE_URL}/progress", headers=headers)
    assert resp.status_code == 200, resp.text
    progress = resp.json()
    print("Progress OK")

if __name__ == "__main__":
    run_tests()

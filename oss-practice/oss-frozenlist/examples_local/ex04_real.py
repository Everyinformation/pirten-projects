from frozenlist import FrozenList


def make_request_key(method, path, query):
    key = FrozenList([method.upper(), path])
    key.extend(f"{name}={query[name]}" for name in sorted(query))
    key.freeze()
    return key


request_key = make_request_key("get", "/users", {"page": 1, "lang": "zh"})
response_cache = {request_key: {"status": 200, "body": "cached users"}}

same_request = make_request_key("GET", "/users", {"lang": "zh", "page": 1})
print(f"request key: {request_key}")
print(f"cache hit: {response_cache[same_request]}")
print(f"same key: {request_key == same_request}")
print(f"same hash: {hash(request_key) == hash(same_request)}")

try:
    request_key.append("unexpected")
except RuntimeError as exc:
    print(f"attempted key mutation: {type(exc).__name__}: {exc}")

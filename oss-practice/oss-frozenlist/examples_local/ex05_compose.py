from functools import lru_cache
from itertools import chain

from frozenlist import FrozenList


@lru_cache(maxsize=2)
def compile_pipeline(stages):
    return " -> ".join(stages)


pipeline = FrozenList(chain(("authenticate", "rate_limit"), ("handler",)))
pipeline.freeze()
print(f"pipeline: {pipeline}")
print(f"compiled: {compile_pipeline(pipeline)}")

equivalent_pipeline = FrozenList(["authenticate", "rate_limit", "handler"])
equivalent_pipeline.freeze()
print(f"equivalent result: {compile_pipeline(equivalent_pipeline)}")
print(f"cache: {compile_pipeline.cache_info()}")

"""Plan a small installation from an in-memory dependency graph."""

from pathlib import Path
import sys


# Prefer the distlib package in this checkout over an installed copy.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from distlib.database import get_required_dists, make_dist, make_graph


def make_release(name, version, requirements=()):
    """Create the metadata an installer might receive from an index."""
    run_requires = []
    if requirements:
        run_requires.append({"requires": list(requirements)})
    return make_dist(
        name,
        version,
        summary="Local installation example",
        mapping={
            "metadata_version": "2.0",
            "name": name,
            "version": version,
            "summary": "Local installation example",
            "run_requires": run_requires,
        },
    )


def main():
    releases = [
        make_release("demo-app", "2.0", ("core-lib>=1", "plugin-lib>=2")),
        make_release("plugin-lib", "2.1", ("core-lib>=1",)),
        make_release("core-lib", "1.4"),
    ]
    graph = make_graph(releases)
    install_order, cycles = graph.topological_sort()

    app = next(dist for dist in releases if dist.name == "demo-app")
    required = sorted(get_required_dists(releases, app), key=lambda dist: dist.name)

    print("install order:", [dist.name for dist in install_order])
    print("demo-app dependency closure:", [dist.name for dist in required])
    print("missing requirements:", "none" if not graph.missing else graph.missing)
    print("cycles:", "none" if not cycles else [dist.name for dist in cycles])
    print("dependency edges:")
    for source in sorted(releases, key=lambda dist: dist.name):
        edges = sorted(
            "{} [{}]".format(target.name, requirement)
            for target, requirement in graph.adjacency_list[source]
        )
        print("  {} -> {}".format(source.name, ", ".join(edges) or "none"))


if __name__ == "__main__":
    main()

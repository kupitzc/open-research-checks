"""Check the local degree/matching obstruction to one proposed induction step."""
from functools import cache
from upper import rails_and_rungs


def main():
    vertices=frozenset(range(1,12))  # 2x6 with corner 0 removed
    adj={v:set() for v in vertices}
    for a,b in rails_and_rungs(6):
        if a in vertices and b in vertices:
            adj[a].add(b)
            adj[b].add(a)

    @cache
    def matching(V):
        if not V:
            return 0
        v=min(V)
        remaining=V-{v}
        return max([matching(remaining)]+[1+matching(remaining-{u}) for u in remaining&adj[v]])

    whole=matching(vertices)
    q={v:1+len(adj[v])-(whole-matching(vertices-{v})) for v in vertices}
    if whole!=5:
        raise ValueError("unexpected matching size")
    for v in (5,6):
        best=min(q[w] for w in adj[v])
        if q[v]!=4 or best!=3:
            raise ValueError("obstruction failed")
        print(f"private {v} at control 1: guaranteed deletion 3 versus own deficit {q[v]}; "
              f"noncontrol deletion 2 versus best neighboring deficit {best}")


if __name__=="__main__":
    main()

"""Dancing links with secondary columns, plus explicit inventory quotas."""


def search(p, emit):
    # Deduplicate columns with identical supports, preserving primary status.
    primary = {tuple(p.vox[c]) for c in p.required}
    secondary = {tuple(v) for v in p.vox.values()} - primary
    cols = sorted(primary) + sorted(secondary)
    m = len(cols)
    L = list(range(-1, m))
    R = list(range(1, m + 2))
    L[0] = len(primary)
    R[len(primary)] = 0
    for j in range(len(primary) + 1, m + 1):
        L[j] = R[j] = j
    U = list(range(m + 1))
    D = U.copy()
    C = U.copy()
    I = U.copy()
    S = [0] * (m + 1)
    last = {}
    for j, ids in enumerate(cols, 1):
        for i in ids:
            a = len(U)
            U.append(U[j])
            D.append(j)
            D[U[j]] = a
            U[j] = a
            S[j] += 1
            C.append(j)
            I.append(i)
            b = last.get(i)
            if b is None:
                L.append(a)
                R.append(a)
            else:
                L.append(b)
                R.append(R[b])
                L[R[b]] = a
                R[b] = a
            last[i] = a

    def cover(c):
        R[L[c]] = R[c]
        L[R[c]] = L[c]
        i = D[c]
        while i != c:
            j = R[i]
            while j != i:
                D[U[j]] = D[j]
                U[D[j]] = U[j]
                S[C[j]] -= 1
                j = R[j]
            i = D[i]

    def uncover(c):
        i = U[c]
        while i != c:
            j = L[i]
            while j != i:
                D[U[j]] = j
                U[D[j]] = j
                S[C[j]] += 1
                j = L[j]
            i = U[i]
        R[L[c]] = L[R[c]] = c

    q = p.quota.copy()
    path = []
    nodes = 0

    def dfs():
        nonlocal nodes
        nodes += 1
        c = R[0]
        if not c:
            if not any(q.values()):
                emit(tuple(path))
            return
        k = R[c]
        while k and S[c] > 1:
            if S[k] < S[c]:
                c = k
            k = R[k]
        cover(c)
        i = D[c]
        while i != c:
            name = p.names[I[i]]
            if q[name]:
                q[name] -= 1
                path.append(I[i])
                j = R[i]
                while j != i:
                    cover(C[j])
                    j = R[j]
                dfs()
                j = L[i]
                while j != i:
                    uncover(C[j])
                    j = L[j]
                path.pop()
                q[name] += 1
            i = D[i]
        uncover(c)

    dfs()
    return nodes

"""Fabrique la copie du projet destinée au public : même historique, mêmes dates, sans l'adresse personnelle du responsable.

Seuls changent l'adresse, dans l'en-tête des commits, et donc les numéros des commits. Le dépôt d'origine n'est jamais modifié.
Refaire la commande sur le même commit donne les mêmes numéros : on peut la relancer juste avant l'ouverture.

Exemple : python scripts/134_public_copy.py --out ../eolien-public --adresse 123+nom@users.noreply.github.com
"""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOT = re.compile(rb"<[^<>]*noreply[^<>]*>")
HASH = re.compile(rb"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,40}\b")


def git(repo, *a, data=None):
    return subprocess.run(["git", "-C", str(repo), *a], input=data, capture_output=True, check=True).stdout  # noqa: S603, S607


def clean(raw, new, public):
    """Un commit : parents traduits, adresse personnelle remplacée, signature retirée (elle ne vaudrait plus)."""
    head, message = raw.split(b"\n\n", 1)
    out, skip = [], False
    for line in head.split(b"\n"):
        if line.startswith(b" "):  # suite de la ligne d'avant : la signature
            if not skip:
                out.append(line)
            continue
        key, _, value = line.partition(b" ")
        skip = key in (b"gpgsig", b"gpgsig-sha256")
        if skip:
            continue
        if key == b"parent":
            value = new[value.decode()].encode()
        elif key in (b"author", b"committer") and not BOT.search(value):
            value = re.sub(rb"<[^<>]*>", b"<" + public + b">", value)
        out.append(key + b" " + value)
    return b"\n".join(out) + b"\n\n" + translate(message, new)


def translate(text, new):
    """Numéros de commits cités : l'ancien, même abrégé, devient le nouveau, à la même longueur."""

    def one(m):
        short = m[0].decode()
        hits = [v for k, v in new.items() if k.startswith(short)]
        return hits[0][: len(short)].encode() if len(hits) == 1 else m[0]

    return HASH.sub(one, text)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--adresse", required=True, help="adresse « noreply » de GitHub, qui remplace l'adresse personnelle")
    p.add_argument("--branche", default="origin/main")
    a = p.parse_args()
    if "noreply" not in a.adresse:
        p.error("donner une adresse noreply de GitHub")
    if a.out.exists():
        p.error(f"{a.out} existe déjà")
    git(ROOT, "init", "-q", "-b", "main", str(a.out.resolve()))
    objects = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()) / "objects"
    (a.out / ".git/objects/info/alternates").write_text(f"{objects}\n")  # lit les fichiers d'origine sans les recopier
    new = {}
    for old in git(ROOT, "rev-list", "--reverse", "--topo-order", a.branche).decode().split():
        raw = clean(git(ROOT, "cat-file", "commit", old), new, a.adresse.encode())
        new[old] = git(a.out, "hash-object", "-w", "-t", "commit", "--stdin", data=raw).decode().strip()
    git(a.out, "update-ref", "refs/heads/main", new[git(ROOT, "rev-parse", a.branche).decode().strip()])
    for tag in git(ROOT, "tag").decode().split():
        at = git(ROOT, "rev-list", "-1", tag).decode().strip()
        if at in new:
            git(a.out, "tag", tag, new[at])
    git(a.out, "reset", "-q", "--hard")
    changed = []
    for f in git(a.out, "ls-files", "*.md").decode().split("\n")[:-1]:
        t = (a.out / f).read_bytes()
        if (u := translate(t, new)) != t:
            (a.out / f).write_bytes(u)
            changed.append(f)
    print(json.dumps(dict(commits=len(new), textes_aux_numeros_traduits=changed), ensure_ascii=False))


if __name__ == "__main__":
    main()

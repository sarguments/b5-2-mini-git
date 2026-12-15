"""Mini Git 명령을 입력받아 실행하고 결과를 출력한다"""

import shlex

from repository import Repository


def format_commits(records, empty="No commits"):
    """로그·검색·조상 출력에 같은 필드를 사용한다"""
    return "\n".join(
        f"commit {node.hash} ({node.author}, {node.timestamp.isoformat(sep=' ')})"
        f"\n{node.message}"
        for node in records
    ) or empty


def execute(repo, command, args, *, quoted_keyword=False):
    """초기화 이후의 명령을 처리하고 한 번에 출력할 결과를 돌려준다"""
    if command == "log":
        if not args:
            return format_commits(repo.log())
        if len(args) == 1 and args[0].startswith("--sort-by="):
            return format_commits(repo.log(args[0].removeprefix("--sort-by=")))
        raise ValueError("Invalid args")

    if command == "path" and len(args) == 2:
        route = repo.path(*args)
        return "Path: " + "->".join(route) if route else "No path"

    if len(args) != 1:
        raise ValueError("Invalid args")
    arg = args[0]
    if command == "branch":
        repo.branch(arg)
        return f"Created branch: {arg}"
    if command == "switch":
        repo.switch(arg)
        return f"Switched to branch: {arg}"
    if command == "commit":
        node = repo.commit(arg)
        return f"[{repo.head} {node.hash}] {node.message}"
    if command == "ancestors":
        return format_commits(repo.ancestors(arg), "No ancestors")
    if command == "search":
        if quoted_keyword:
            matches = repo.search(arg)
        elif arg.startswith("--author="):
            name = arg.removeprefix("--author=")
            if not name.strip():
                raise ValueError("Invalid args")
            matches = repo.search_author(name)
        elif arg.startswith("--"):
            raise ValueError("Invalid args")
        else:
            matches = repo.search(arg)
        count = len(matches)
        header = f"Found {count} {'commit' if count == 1 else 'commits'}."
        return header + "\n" + format_commits(matches) if count else header
    raise ValueError("Invalid args")


def main():
    """따옴표를 해석하며 잘못된 입력 뒤에도 같은 세션에서 계속 실행한다"""
    repo = None
    while True:
        try:
            line = input("mini-git> ")
        except (EOFError, KeyboardInterrupt):
            break
        try:
            words = shlex.split(line)
        except ValueError:
            print("Invalid args")
            continue
        if not words:
            continue
        command, *args = words
        command = command.lower()
        try:
            if any(not arg.strip() for arg in args):
                raise ValueError("Invalid args")
            if command in ("exit", "quit"):
                if args:
                    raise ValueError("Invalid args")
                break
            if command == "init":
                if len(args) != 1:
                    raise ValueError("Invalid args")
                if repo is not None:
                    raise ValueError("Already initialized")
                repo = Repository(args[0])
                print("Initialized repository.")
                print(f"Current branch: {repo.head}\nCurrent user: {repo.author}")
            elif repo is None:
                print("Not initialized")
            else:
                # shlex.split은 "--author=Bob"과 --author="Bob"을 같은 문자열로 바꾼다.
                # 메시지 검색과 작성자 검색을 구분하려고 원래 인자가 따옴표로 시작했는지 확인한다.
                parts = line.split(maxsplit=1)
                quoted = command == "search" and len(parts) == 2 and parts[1][0] in ("'", '"')
                print(execute(repo, command, args, quoted_keyword=quoted))
        except ValueError as error:
            print(error)


if __name__ == "__main__":
    main()

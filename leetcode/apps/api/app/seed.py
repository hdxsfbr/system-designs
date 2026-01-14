import logging
from sqlalchemy import func, select
from .db import get_session_factory
from .models import Problem

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("api.seed")


EXAMPLE_PROBLEMS = [
    {
        "slug": "two-sum",
        "title": "Two Sum",
        "difficulty": "Easy",
        "statement_md": "Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target.",
        "stubs": {
            "python": "def two_sum(nums: list[int], target: int) -> list[int]:\n    # TODO: implement\n    pass\n",
            "javascript": "function twoSum(nums, target) {\n  // TODO: implement\n}\n",
        },
        "judge_spec": {
            "entrypoint": "two_sum",
            "tests": [
                {"input": [[2, 7, 11, 15], 9], "output": [0, 1]},
                {"input": [[3, 2, 4], 6], "output": [1, 2]},
                {"input": [[3, 3], 6], "output": [0, 1]},
            ],
        },
    },
    {
        "slug": "reverse-linked-list",
        "title": "Reverse Linked List",
        "difficulty": "Easy",
        "statement_md": "Reverse a singly linked list.",
        "stubs": {
            "python": "def reverse_list(values: list[int]) -> list[int]:\n    # TODO: implement\n    pass\n",
            "javascript": "function reverseList(values) {\n  // TODO: implement\n}\n",
        },
        "judge_spec": {
            "entrypoint": "reverse_list",
            "tests": [
                {"input": [[1, 2, 3, 4, 5]], "output": [5, 4, 3, 2, 1]},
                {"input": [[1]], "output": [1]},
                {"input": [ [] ], "output": []},
            ],
        },
    },
    {
        "slug": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "Easy",
        "statement_md": "Given a string s containing just the characters '(', ')', '{', '}', '[' and ']', determine if the input string is valid.",
        "stubs": {
            "python": "def is_valid(s: str) -> bool:\n    # TODO: implement\n    pass\n",
            "javascript": "function isValid(s) {\n  // TODO: implement\n}\n",
        },
        "judge_spec": {
            "entrypoint": "is_valid",
            "tests": [
                {"input": ["()"], "output": True},
                {"input": ["()[]{}"], "output": True},
                {"input": ["(]"], "output": False},
                {"input": ["([)]"], "output": False},
            ],
        },
    },
    {
        "slug": "merge-intervals",
        "title": "Merge Intervals",
        "difficulty": "Medium",
        "statement_md": "Given an array of intervals where intervals[i] = [start_i, end_i], merge all overlapping intervals, and return an array of the non-overlapping intervals that cover all the intervals in the input.",
        "stubs": {
            "python": "def merge(intervals: list[list[int]]) -> list[list[int]]:\n    # TODO: implement\n    pass\n",
            "javascript": "function merge(intervals) {\n  // TODO: implement\n}\n",
        },
        "judge_spec": {
            "entrypoint": "merge",
            "tests": [
                {"input": [[[1, 3], [2, 6], [8, 10], [15, 18]]], "output": [[1, 6], [8, 10], [15, 18]]},
                {"input": [[[1, 4], [4, 5]]], "output": [[1, 5]]},
            ],
        },
    },
    {
        "slug": "word-ladder",
        "title": "Word Ladder",
        "difficulty": "Hard",
        "statement_md": "Given two words beginWord and endWord, and a dictionary wordList, return the number of words in the shortest transformation sequence from beginWord to endWord, or 0 if no such sequence exists.",
        "stubs": {
            "python": "def ladder_length(begin_word: str, end_word: str, word_list: list[str]) -> int:\n    # TODO: implement\n    pass\n",
            "javascript": "function ladderLength(beginWord, endWord, wordList) {\n  // TODO: implement\n}\n",
        },
        "judge_spec": {
            "entrypoint": "ladder_length",
            "tests": [
                {"input": ["hit", "cog", ["hot", "dot", "dog", "lot", "log", "cog"]], "output": 5},
                {"input": ["hit", "cog", ["hot", "dot", "dog", "lot", "log"]], "output": 0},
            ],
        },
    },
]


def seed_problems() -> None:
    session_factory = get_session_factory()
    with session_factory() as session:
        existing = session.execute(select(func.count()).select_from(Problem)).scalar_one()
        if existing == 0:
            for problem in EXAMPLE_PROBLEMS:
                session.add(
                    Problem(
                        slug=problem["slug"],
                        title=problem["title"],
                        difficulty=problem["difficulty"],
                        statement_md=problem["statement_md"],
                        stubs=problem["stubs"],
                        judge_spec=problem["judge_spec"],
                    )
                )
            session.commit()
            logger.info("Inserted %s problems", len(EXAMPLE_PROBLEMS))
            return

        updated = 0
        for problem in EXAMPLE_PROBLEMS:
            existing_problem = session.execute(
                select(Problem).where(Problem.slug == problem["slug"])
            ).scalar_one_or_none()
            if existing_problem:
                existing_problem.judge_spec = problem["judge_spec"]
                existing_problem.stubs = problem["stubs"]
                updated += 1
        session.commit()
        logger.info("Updated judge_spec for %s problems", updated)


if __name__ == "__main__":
    seed_problems()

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
    },
    {
        "slug": "reverse-linked-list",
        "title": "Reverse Linked List",
        "difficulty": "Easy",
        "statement_md": "Reverse a singly linked list.",
        "stubs": {
            "python": "class ListNode:\n    def __init__(self, val=0, next=None):\n        self.val = val\n        self.next = next\n\n\ndef reverse_list(head: ListNode) -> ListNode:\n    # TODO: implement\n    pass\n",
            "javascript": "function reverseList(head) {\n  // TODO: implement\n}\n",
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
    },
]


def seed_problems() -> None:
    session_factory = get_session_factory()
    with session_factory() as session:
        existing = session.execute(select(func.count()).select_from(Problem)).scalar_one()
        if existing > 0:
            logger.info("Problems table already populated; skipping seed")
            return

        for problem in EXAMPLE_PROBLEMS:
            session.add(
                Problem(
                    slug=problem["slug"],
                    title=problem["title"],
                    difficulty=problem["difficulty"],
                    statement_md=problem["statement_md"],
                    stubs=problem["stubs"],
                )
            )
        session.commit()
        logger.info("Inserted %s problems", len(EXAMPLE_PROBLEMS))


if __name__ == "__main__":
    seed_problems()

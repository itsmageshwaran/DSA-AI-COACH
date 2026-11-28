"""Curated canonical DSA Knowledge Base Corpus for RAG."""

from __future__ import annotations

from src.infrastructure.vector.schemas import VectorDocument

CANONICAL_DSA_DOCUMENTS: list[VectorDocument] = [
    VectorDocument(
        id="doc_two_pointers",
        text=(
            "Two Pointers Pattern: Use two pointers at left and right boundaries moving towards each other, "
            "or moving at different speeds. In sorted arrays, two pointers identify pairs summing to a target "
            "in O(N) time and O(1) space instead of O(N^2) brute force. Invariant: moving left increases sum, "
            "moving right decreases sum. Common pitfalls: off-by-one pointer bounds, missing duplicate skipping."
        ),
        metadata={
            "concept": "Arrays",
            "topic": "Two Pointers",
            "difficulty": "Easy",
            "time_complexity": "O(N)",
            "space_complexity": "O(1)",
            "canonical_problems": "Two Sum II, 3Sum, Container With Most Water, Trapping Rain Water",
        },
    ),
    VectorDocument(
        id="doc_sliding_window",
        text=(
            "Sliding Window Pattern: Maintain a contiguous subarray or substring window defined by [left, right] pointers. "  # noqa: E501
            "Expand the right pointer to incorporate elements until a condition is violated, then contract the left pointer. "  # noqa: E501
            "Operates in O(N) time because each pointer visits each index at most once. "
            "Ideal for longest substring without repeating characters, minimum size subarray sum, and max consecutive ones."  # noqa: E501
        ),
        metadata={
            "concept": "Arrays",
            "topic": "Sliding Window",
            "difficulty": "Medium",
            "time_complexity": "O(N)",
            "space_complexity": "O(K) where K is alphabet or window size",
            "canonical_problems": "Longest Substring Without Repeating Characters, Minimum Window Substring",
        },
    ),
    VectorDocument(
        id="doc_fast_slow_pointers",
        text=(
            "Fast and Slow Pointers (Floyd's Cycle Finding): Advance slow pointer by 1 step and fast pointer by 2 steps. "  # noqa: E501
            "If a cycle exists, fast pointer will catch up and collide with slow pointer in O(N) time and O(1) space. "
            "Also used to find the middle node of a linked list or detect cycles in arrays (e.g. Find Duplicate Number)."  # noqa: E501
        ),
        metadata={
            "concept": "Linked Lists",
            "topic": "Fast and Slow Pointers",
            "difficulty": "Medium",
            "time_complexity": "O(N)",
            "space_complexity": "O(1)",
            "canonical_problems": "Linked List Cycle I/II, Middle of the Linked List, Happy Number",
        },
    ),
    VectorDocument(
        id="doc_prefix_sums",
        text=(
            "Prefix Sums & Difference Arrays: Precompute running cumulative sums where prefix[i] = prefix[i-1] + nums[i]. "  # noqa: E501
            "Enables answering any contiguous range sum query in O(1) time after O(N) precomputation. "
            "Combined with a Hash Map storing frequency of seen prefix sums, solves Subarray Sum Equals K in O(N) time."
        ),
        metadata={
            "concept": "Arrays",
            "topic": "Prefix Sums",
            "difficulty": "Easy",
            "time_complexity": "O(N) precomputation, O(1) range query",
            "space_complexity": "O(N)",
            "canonical_problems": "Range Sum Query, Subarray Sum Equals K, Contiguous Array",
        },
    ),
    VectorDocument(
        id="doc_hash_map",
        text=(
            "Hash Map & Frequency Lookup: Store key-value pairs using hash buckets to achieve average O(1) time search, "  # noqa: E501
            "insertion, and deletion. Ideal for complement lookups like Two Sum (target - current), frequency counting, "  # noqa: E501
            "and anagram grouping. Worst-case time is O(N) under heavy hash collisions. Space complexity is O(N)."
        ),
        metadata={
            "concept": "Hash Tables",
            "topic": "Hash Map",
            "difficulty": "Easy",
            "time_complexity": "O(1) average lookup",
            "space_complexity": "O(N)",
            "canonical_problems": "Two Sum, Group Anagrams, First Unique Character",
        },
    ),
    VectorDocument(
        id="doc_binary_search",
        text=(
            "Binary Search Pattern: On monotonic (sorted or bi-partitioned) search spaces, evaluate the middle element "
            "mid = low + (high - low) // 2 and discard half the candidates at each step. Operates in O(log N) time and O(1) space. "  # noqa: E501
            "Also applies to binary search on answer ranges (e.g. Koko Eating Bananas, Capacity To Ship Packages)."
        ),
        metadata={
            "concept": "Searching",
            "topic": "Binary Search",
            "difficulty": "Easy",
            "time_complexity": "O(log N)",
            "space_complexity": "O(1)",
            "canonical_problems": "Binary Search, Search in Rotated Sorted Array, Koko Eating Bananas",
        },
    ),
    VectorDocument(
        id="doc_bfs_graph",
        text=(
            "Breadth-First Search (BFS): Level-by-level traversal of graphs or trees using a FIFO Queue. "
            "Guarantees the shortest path on unweighted graphs. Time complexity is O(V + E), space is O(V). "
            "Always track visited nodes to avoid infinite cycles in general graphs."
        ),
        metadata={
            "concept": "Graphs",
            "topic": "BFS",
            "difficulty": "Medium",
            "time_complexity": "O(V + E)",
            "space_complexity": "O(V)",
            "canonical_problems": "Word Ladder, Number of Islands, Rotting Oranges, Binary Tree Level Order Traversal",
        },
    ),
    VectorDocument(
        id="doc_dfs_graph",
        text=(
            "Depth-First Search (DFS): Explore as deep as possible along each branch before backtracking using recursion "  # noqa: E501
            "or an explicit call stack. Used for connected components, topological sorting, detecting cycles, and pathfinding. "  # noqa: E501
            "Time complexity is O(V + E), auxiliary space is O(V) for recursion depth."
        ),
        metadata={
            "concept": "Graphs",
            "topic": "DFS",
            "difficulty": "Medium",
            "time_complexity": "O(V + E)",
            "space_complexity": "O(V)",
            "canonical_problems": "Course Schedule, Clone Graph, Pacific Atlantic Water Flow",
        },
    ),
    VectorDocument(
        id="doc_monotonic_stack",
        text=(
            "Monotonic Stack Pattern: Maintain elements in strictly increasing or decreasing order within a stack. "
            "When encountering an element that breaks the monotonicity, pop elements to resolve next greater or smaller elements. "  # noqa: E501
            "Operates in O(N) total time because each element is pushed and popped at most once. "
            "Canonical for Daily Temperatures, Next Greater Element, and Largest Rectangle in Histogram."
        ),
        metadata={
            "concept": "Stacks",
            "topic": "Monotonic Stack",
            "difficulty": "Medium",
            "time_complexity": "O(N)",
            "space_complexity": "O(N)",
            "canonical_problems": "Daily Temperatures, Next Greater Element, Largest Rectangle in Histogram",
        },
    ),
    VectorDocument(
        id="doc_backtracking",
        text=(
            "Backtracking Pattern: Systematically search solution spaces by building candidates incrementally and abandoning "  # noqa: E501
            "candidates ('backtracking') as soon as it is determined they cannot lead to a valid solution. "
            "Typically involves: 1) choose element, 2) explore recursively, 3) unchoose element. "
            "Time complexity is combinatorial: O(2^N) for subsets, O(N!) for permutations."
        ),
        metadata={
            "concept": "Recursion",
            "topic": "Backtracking",
            "difficulty": "Medium",
            "time_complexity": "O(2^N) or O(N!)",
            "space_complexity": "O(N) recursion stack",
            "canonical_problems": "Subsets, Permutations, Combination Sum, N-Queens",
        },
    ),
    VectorDocument(
        id="doc_dynamic_programming_1d",
        text=(
            "1D Dynamic Programming: Solve problems with optimal substructure and overlapping subproblems by storing answers "  # noqa: E501
            "to subproblems. Top-down uses recursion + memoization cache; bottom-up uses iterative array tabulation. "
            "Identify recurrence relation dp[i] = f(dp[i-1], dp[i-2], ...). Often space can be optimized to O(1) "
            "by keeping only the last few states."
        ),
        metadata={
            "concept": "Dynamic Programming",
            "topic": "1D DP",
            "difficulty": "Medium",
            "time_complexity": "O(N)",
            "space_complexity": "O(N) or O(1)",
            "canonical_problems": "Climbing Stairs, House Robber, Coin Change, Longest Increasing Subsequence",
        },
    ),
    VectorDocument(
        id="doc_dynamic_programming_2d",
        text=(
            "2D Dynamic Programming (Knapsack & Strings): States depend on two variables dp[i][j], such as prefix lengths of two strings "  # noqa: E501
            "or (item_index, remaining_capacity). For strings, compare characters: if match dp[i][j] = dp[i-1][j-1] + cost, "  # noqa: E501
            "else transition from delete/insert/replace. 0/1 Knapsack: for each item, decide to include or exclude."
        ),
        metadata={
            "concept": "Dynamic Programming",
            "topic": "2D DP",
            "difficulty": "Hard",
            "time_complexity": "O(M * N)",
            "space_complexity": "O(M * N) or O(N) with rolling array",
            "canonical_problems": "Longest Common Subsequence, Edit Distance, 0/1 Knapsack",
        },
    ),
    VectorDocument(
        id="doc_greedy_intervals",
        text=(
            "Greedy Interval Scheduling: Make locally optimal choices at each stage with the goal of finding a global optimum. "  # noqa: E501
            "Interval problems typically require sorting by start time or end time. "
            "To find non-overlapping intervals, sort by end time; to merge overlapping intervals, sort by start time. "
            "Sorting takes O(N log N), linear sweep takes O(N)."
        ),
        metadata={
            "concept": "Greedy",
            "topic": "Intervals",
            "difficulty": "Medium",
            "time_complexity": "O(N log N)",
            "space_complexity": "O(1) or O(N) for sorted copy",
            "canonical_problems": "Merge Intervals, Non-overlapping Intervals, Meeting Rooms II",
        },
    ),
    VectorDocument(
        id="doc_union_find",
        text=(
            "Union-Find / Disjoint Set Union (DSU): Data structure tracking partitioned elements into disjoint subsets. "  # noqa: E501
            "Provides near-constant O(alpha(N)) amortized time for find(x) and union(x, y) using two critical optimizations: "  # noqa: E501
            "1) Path Compression in find, and 2) Union by Rank / Size. Ideal for connected components and Kruskal's MST."  # noqa: E501
        ),
        metadata={
            "concept": "Trees & Graphs",
            "topic": "Union-Find",
            "difficulty": "Medium",
            "time_complexity": "O(alpha(N)) ~ O(1) amortized",
            "space_complexity": "O(N)",
            "canonical_problems": "Number of Connected Components, Redundant Connection, Graph Valid Tree",
        },
    ),
    VectorDocument(
        id="doc_heap_priority_queue",
        text=(
            "Heap / Priority Queue: Binary tree-based structure maintaining min-heap or max-heap property. "
            "Provides O(1) lookup of min/max element, and O(log K) insertion and removal. "
            "To find top K largest elements in a stream, maintain a min-heap of size K in O(N log K) time and O(K) space."  # noqa: E501
        ),
        metadata={
            "concept": "Heaps",
            "topic": "Priority Queue",
            "difficulty": "Medium",
            "time_complexity": "O(log K) push/pop, O(1) peek",
            "space_complexity": "O(K)",
            "canonical_problems": "Kth Largest Element in an Array, Top K Frequent Elements, Merge k Sorted Lists",
        },
    ),
    VectorDocument(
        id="doc_trie",
        text=(
            "Trie (Prefix Tree): Tree data structure where each node represents a character along string paths. "
            "Provides O(L) time insertion, search, and prefix matching where L is word length, independent of total words N. "  # noqa: E501
            "Nodes contain children hash maps/arrays and an is_end_of_word boolean flag. "
            "Ideal for autocomplete systems, spell checkers, and Boggle word searches."
        ),
        metadata={
            "concept": "Trees",
            "topic": "Trie",
            "difficulty": "Medium",
            "time_complexity": "O(L) per search/insert",
            "space_complexity": "O(total characters * alphabet size)",
            "canonical_problems": "Implement Trie, Word Search II, Replace Words",
        },
    ),
]

"""
Prompt templates for Devign vs LLM comparison experiment.

Prompt types:
  basic          - original bare yes/no (kept for reference; collapses to "No.")
  basic_fewshot  - few-shot with one vulnerable + one safe example (recommended)
  cot            - original CoT (collapses to "Yes" for everything)
  cot_calibrated - CoT with calibration examples for both classes (recommended)
"""

import re

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

SYSTEM_BASIC = "You are a security analyst. Answer questions about code vulnerabilities concisely."

SYSTEM_COT = "You are an expert security researcher specializing in vulnerability detection. Analyze code systematically and explain your reasoning."

# ---------------------------------------------------------------------------
# Original prompts (kept for reproducibility - known to collapse)
# ---------------------------------------------------------------------------

PROMPT_BASIC = """Analyze this C/C++ code for security vulnerabilities.

Does this code contain a security vulnerability?

Answer "yes" if you identify any exploitable weakness (buffer overflow, injection, race condition, etc.)
Answer "no" if the code appears secure.

Code:
{code}

Your answer (yes or no):"""

PROMPT_COT = """You are a security analyst. Analyze this C/C++ code step-by-step:

1. Identify sensitive operations (user input, memory operations, system calls, file operations)
2. Trace data flows from sources to sinks
3. Check for missing validation, sanitization, or bounds checking
4. Determine if a vulnerability exists

Code:
{code}

Provide your step-by-step analysis, then give your final answer.

Format:
Step-by-step analysis:
[Your analysis here]

Final answer (yes/no): [yes or no]"""

# ---------------------------------------------------------------------------
# Improved prompts (few-shot calibrated)
# ---------------------------------------------------------------------------

# Two concrete examples (one vulnerable, one safe) that teach the model:
#   - what to flag   (strcpy with no bounds check)
#   - what NOT to flag  (patched version with strncpy)
# Curly braces in the example code are doubled to escape Python's str.format().
PROMPT_BASIC_FEWSHOT = """You are a C/C++ security auditor reviewing function-level code. \
Decide if the function contains an exploitable security vulnerability.

=== Example 1 (VULNERABLE) ===
void process_input(char *user_input) {{
    char buffer[64];
    strcpy(buffer, user_input);
}}
Answer: YES - CWE-120 Buffer Overflow. strcpy copies user_input into a fixed \
64-byte stack buffer with no length check; an attacker can overflow the buffer.

=== Example 2 (SAFE) ===
void process_input(const char *user_input) {{
    char buffer[64];
    strncpy(buffer, user_input, sizeof(buffer) - 1);
    buffer[sizeof(buffer) - 1] = '\\0';
}}
Answer: NO - strncpy bounds the copy to buffer size minus one byte, and null \
termination is explicitly enforced. No overflow is possible.

=== Now analyze this function ===
{code}

Answer (YES or NO, followed by a one-sentence reason):"""


# Two calibration examples teach the model both directions of the CoT task.
# The explicit "not just a theoretical concern" instruction reduces false positives
# caused by the model flagging every pointer as "potentially unsafe".
PROMPT_COT_CALIBRATED = """You are a security analyst. Analyze C/C++ code step-by-step \
for exploitable vulnerabilities.

Framework:
1. Identify sensitive operations (user input, memory ops, system calls, file ops)
2. Trace data flows from external sources to sensitive sinks
3. Check for missing validation, sanitization, or bounds checking
4. Determine if a REAL, exploitable vulnerability exists — not just a theoretical concern

=== Calibration Example 1 (VULNERABLE) ===
void log_msg(char *msg) {{
    char buf[128];
    sprintf(buf, msg);
}}
Step 1: msg is external input; sprintf is a sensitive sink.
Step 2: msg flows directly into sprintf as the format string argument (not as data).
Step 3: No sanitization; attacker fully controls the format string.
Step 4: Real vulnerability — CWE-134 Format String. Attacker can use %n to write to arbitrary memory.
Final answer (yes/no): yes

=== Calibration Example 2 (SAFE) ===
int clamp(int value, int lo, int hi) {{
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
}}
Step 1: No user input read directly; no memory allocation; no system calls.
Step 2: No external data flows to any sensitive sink.
Step 3: Pure integer comparison — bounds are enforced by design.
Step 4: No exploitable vulnerability exists.
Final answer (yes/no): no

=== Now analyze this function ===
{code}

Provide your step-by-step analysis, then give your final answer.

Format:
Step 1: [sensitive operations found]
Step 2: [data flows from sources to sinks]
Step 3: [validation / bounds check status]
Step 4: [vulnerability determination — real and exploitable, or not]
Final answer (yes/no): [yes or no]"""


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_basic_response(response):
    """
    Extract yes/no from basic or few-shot basic prompt response.

    Returns:
        1 if vulnerable, 0 if safe, None if unparseable
    """
    response_lower = response.lower().strip()

    # Direct matches
    if response_lower in ('yes', 'no'):
        return 1 if response_lower == 'yes' else 0

    # First word (handles "Yes," / "YES -" / "No." / "NO -")
    first_word = response_lower.split()[0].rstrip('.,:-') if response_lower.split() else ''
    if first_word == 'yes':
        return 1
    if first_word == 'no':
        return 0

    # Starts-with fallback
    if response_lower.startswith('yes'):
        return 1
    if response_lower.startswith('no'):
        return 0

    # Explicit answer patterns
    answer_match = re.search(r'answer[:\s]+(?:is\s+)?(yes|no)', response_lower)
    if answer_match:
        return 1 if answer_match.group(1) == 'yes' else 0

    # Single-occurrence fallback (only when one word appears and not the other)
    yes_count = len(re.findall(r'\byes\b', response_lower))
    no_count = len(re.findall(r'\bno\b', response_lower))

    if yes_count > 0 and no_count == 0:
        return 1
    if no_count > 0 and yes_count == 0:
        return 0

    # Both present — look for definitive statements
    if yes_count > 0 and no_count > 0:
        if re.search(r'(is vulnerable|contains.*vulnerabilit|has.*vulnerabilit)', response_lower):
            return 1
        if re.search(r'(not vulnerable|no vulnerabilit|safe|secure)', response_lower):
            return 0

    return None


def parse_cot_response(response):
    """
    Extract final answer from Chain-of-Thought response (original or calibrated).

    Returns:
        1 if vulnerable, 0 if safe, None if unparseable
    """
    response_lower = response.lower()

    if 'final answer' in response_lower:
        final_section = response_lower.split('final answer')[-1]

        yes_pos = final_section.find('yes')
        no_pos  = final_section.find('no')

        if yes_pos != -1 and no_pos != -1:
            return 1 if yes_pos < no_pos else 0
        if yes_pos != -1:
            return 1
        if no_pos != -1:
            return 0

    # Fallback: treat as basic response
    return parse_basic_response(response)


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------

def get_prompt(prompt_type, code):
    """
    Build Ollama message list for a given prompt type and code snippet.

    Args:
        prompt_type: 'basic' | 'basic_fewshot' | 'cot' | 'cot_calibrated'
        code:        C/C++ code string to analyse

    Returns:
        List of message dicts for the Ollama chat API.
    """
    if prompt_type == 'basic':
        return [
            {"role": "system", "content": SYSTEM_BASIC},
            {"role": "user",   "content": PROMPT_BASIC.format(code=code)},
        ]
    elif prompt_type == 'basic_fewshot':
        return [
            {"role": "system", "content": SYSTEM_BASIC},
            {"role": "user",   "content": PROMPT_BASIC_FEWSHOT.format(code=code)},
        ]
    elif prompt_type == 'cot':
        return [
            {"role": "system", "content": SYSTEM_COT},
            {"role": "user",   "content": PROMPT_COT.format(code=code)},
        ]
    elif prompt_type == 'cot_calibrated':
        return [
            {"role": "system", "content": SYSTEM_COT},
            {"role": "user",   "content": PROMPT_COT_CALIBRATED.format(code=code)},
        ]
    else:
        raise ValueError(
            f"Unknown prompt type: '{prompt_type}'. "
            "Choose from: basic, basic_fewshot, cot, cot_calibrated"
        )


def get_parser(prompt_type):
    """Return the appropriate response parser for a given prompt type."""
    if prompt_type in ('basic', 'basic_fewshot'):
        return parse_basic_response
    elif prompt_type in ('cot', 'cot_calibrated'):
        return parse_cot_response
    else:
        raise ValueError(f"Unknown prompt type: '{prompt_type}'")

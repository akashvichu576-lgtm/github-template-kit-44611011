# Prompt 01: <short title>

**Task:** what I wanted the AI to do

## Weak prompt (before)
```
paste the original prompt here
```
1. get a simple explanation of how to become an astronaut  for first year students.
weak prompt:explain about astornaut
## Improved prompt (after)
```
ROLE:You are an astronaut with 30–40 years of experience in spaceflight, teaching first-year university students.
TASK:Explain the pathway and requirements to become an astronaut.
CONTEXT:The audience is first-year students (ages 18–19) starting college. 
INSTRUCTIONS / CONSTRAINTS: - Maximum 500 words.
                            - Use simple, clear teaching language and explain any technical terms.
                            - Keep it objective and matter-of-fact; avoid motivational speeches or personal pep talks.
FORMAT / AUDIENCE / TONE:- Start with one short introductory paragraph.
                         - Follow with 4 bullet points covering: (1) Studies, (2) Practical tips/steps, (3) Experience, and (4) Mindset/ideology.

## Scores (1 to 5)
| Tool    | Version | Relevance | Format | Tone | Accuracy |
|---------|---------|-----------|--------|------|----------|
| ChatGPT | before  |     3     |   3    |  2   |    3     |
| ChatGPT | after   |     5     |   5    |  4   |    5     |
| Gemini  | before  |     2     |   3    |  3   |    3     |
| Gemini  | after   |     4     |   5    |  5   |    4     |
| Claude  | before  |     3     |   2    |  2   |    3     |
| Claude  | after   |     4     |   4    |  5   |    4     |
| Copilot | before  |     2     |   2    |  2   |    3     |
| Copilot | after   |     3     |   4    |  5   |    4     |

## Failure observed:

The weak prompt (explain about astornaut) is too broad and has a typo (astornaut), leading models to give a generic overview of what an astronaut is rather than how first-year college students (18–19) become one.

In the improved prompt draft, banning both advice and inspiration conflicts with asking for tips and ideology (mindset/philosophy).

## Change made:

Added explicit role, task, audience age/level, word limit, formatting structure, and cleaner wording so the contradiction between constraints and requested bullets is resolved.

## Result after change:
Improved / No change / Worse:Improved

## Honest conclusion:
Structuring the prompt with a clear role, audience context, and output format dramatically improves focus and usefulness for 18–19-year-old first-year students compared to a one-line prompt. To get consistent results across ChatGPT, Gemini, Claude, and Copilot, make sure your constraints do not contradict the bullet categories you request (for example, ask for practical requirements/steps instead of tips if you truly want zero advice).
![alt text](image.png)#chatgpt simple prompt
![alt text](image-1.png)#chatgpt improved prompt
![alt text](image-2.png)# gemini simple prompt
![alt text](image-3.png)#gemini improved prompt
![alt text](image-4.png)#claude simple prompt
![alt text](image-5.png)#claude improved prompt
![alt text](image-6.png)#copilot simple prompt
![alt text](image-7.png)#copilot improved prompt


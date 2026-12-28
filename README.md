# <img src="frontend/public/icon.svg" alt="" width="36" align="absmiddle"> LLM-assisted Research Ideation Prototype

A tool that helps researchers turn a rough idea into a short research proposal, with AI that finds papers, writes drafts, and gives feedback.

This prototype accompanies our paper:

> Houjiang Liu, Yujin Choi, Sanjana Gautam, Gabriel Jaffe, Soo Young Rieh, and Matthew Lease. 2026. Who Owns Creativity and Who Does the Work? Investigating Creative Agency in LLM-assisted Research Ideation across Different Control Configurations. *arXiv preprint* arXiv:2601.12152. https://arxiv.org/abs/2601.12152

![The research ideation tool, called ResearchGuru in the app, with a full draft: literature synthesis, research goals, and study plan](research_ideation_UI.jpg)

## Overview

When AI helps write a research proposal, whose idea is it? And does giving researchers more control over the AI make the work feel more like their own?

To explore these questions, we built one tool with three versions, each giving people a different amount of control. We then asked 54 researchers to develop their own ideas with it, 18 per version. In short, we found that:
- **More control did not necessarily help.** People with more control did not feel clearly more supported in being creative, and their workload was not clearly different.
- **The work changed.** Researchers spent less effort coming up with and drafting ideas, and more effort judging and improving what the AI wrote.
- **Ownership had two sides.** People decided whose idea it was by asking who came up with it and who did the work.

## Three versions

Choose a version from the menu at the top of the page. The app uses flower names to represent different level of control.

| Version in the app | Name in the paper | What you can do |
| --- | --- | --- |
| Sunflower | Intensive control | Everything: choose papers, edit the text, ask for rewrites, and give your own feedback |
| Rose | Medium control | Choose papers, give the AI instructions, and pick from its suggested improvements, but not edit the text yourself |
| Daisy | Low control | Start with an idea and let the AI choose the papers, write, and revise |

## Quick Start

You need Python 3.11, Node.js (18, 20, 22 or newer), and an AWS account with access to Claude models on [Amazon Bedrock](https://aws.amazon.com/bedrock/) or setup your own LLM APIs.

**1. Add your settings.** Create a file named `.env` in the project folder (git-ignored):

```bash
AWS_ACCESS_KEY_ID=your-key-id
AWS_SECRET_ACCESS_KEY=your-secret-key
AWS_DEFAULT_REGION=us-east-1
VITE_API_URL=http://localhost:5001
```

**2. Start the backend.**

```bash
# Set up environment
conda create -n research-ideation python=3.11
conda activate research-ideation

# Install dependencies
cd backend
pip install -r requirements.txt

# Run the backend
flask --app app run --port 5001
```

**3. Start the website** in a second terminal, from the project folder:

```bash
cd frontend
npm ci
npm run dev
```

Then open http://localhost:5173.

The paper library is not part of this repository, so yours starts empty. It fills up as you search for papers and generate proposals.

## Settings (optional)

Add any of these to `.env`:

| Setting | What it does |
| --- | --- |
| `BEDROCK_CHAT_MODEL` | The model that writes. The default is Claude Sonnet 4.6. |
| `BEDROCK_EVAL_MODEL` | The model that gives feedback. The default is Claude Sonnet 5.5, so the writer doesn't grade its own work. |
| `OPENALEX_API_KEY` | Your key for paper searches on [OpenAlex](https://openalex.org/). |

## Features

#### 1. Seed Ideas

Not sure where to start? Type a few topics, and the AI suggests three research ideas to choose from.

#### 2. Proposal Writing

Turn an idea into a short proposal with three parts: a literature synthesis, research goals, and a study plan.

- Searches OpenAlex and arXiv for related papers, or lets you pick them yourself
- Cites the papers it uses, so you can check the sources
- Shows what the AI is doing in a log at the bottom of the page

#### 3. Editing and Rewriting

Edit the text yourself, or select a passage and tell the AI how to change it. You can compare a section with its previous version and go back if you prefer it.

#### 4. Feedback and Revision

Ask the AI to review the proposal, then choose which suggestions it should use to revise it.

- Starts with three criteria: novelty, feasibility, and impact
- Lets you change the criteria or add your own
- Lets you add your own feedback next to the AI's

#### 5. Download

Save the finished proposal as a Markdown file.

Some features are only in the versions with more control. See [Three versions](#three-versions).

## Differences from the paper

We have updated the tool since the study, so its results will differ from what participants saw.

| | In the study | In this repository |
| --- | --- | --- |
| Writing | GPT-4.1 | Claude Sonnet 4.6 |
| Feedback | Claude Sonnet 3.7 | Claude Sonnet 5.5 |
| Paper sources | Semantic Scholar and arXiv | OpenAlex and arXiv |
| Finding passages in papers | Search by meaning (embeddings) | An AI agent that searches by keywords |

## Citation

```bibtex
@misc{liu2026creativeagency,
  title         = {Who Owns Creativity and Who Does the Work? Investigating Creative Agency in {LLM}-assisted Research Ideation across Different Control Configurations},
  author        = {Liu, Houjiang and Choi, Yujin and Gautam, Sanjana and Jaffe, Gabriel and Rieh, Soo Young and Lease, Matthew},
  year          = {2026},
  eprint        = {2601.12152},
  archivePrefix = {arXiv},
  primaryClass  = {cs.HC},
  doi           = {10.48550/arXiv.2601.12152},
  url           = {https://arxiv.org/abs/2601.12152}
}
```

## Acknowledgments

This work was supported by the [NSF-Simons AI Institute for Cosmic Origins (CosmicAI)](https://www.cosmicai.org/) under NSF Cooperative Agreement 2421782 and Simons Foundation grant MPS-AI-00010515, and by Good Systems, the Information Department, and a Research Fellowship at the University of Texas at Austin.

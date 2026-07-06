# StreamlineHQ: What's Actually Driving Our Customers Away?

An end-to-end analysis of 500,000 subscription customers — from raw, messy data through to the two things that actually predict churn.

## The question I set out to answer

StreamlineHQ is a subscription business with three plan tiers. Like a lot of subscription companies, it had a churn problem and a vague sense of unease: customers were leaving, marketing spend was going out across six channels, and nobody could say with any confidence *which* customers were at risk or *why*. The brief I gave myself was simple to state and harder to answer — figure out what's driving churn, and where the revenue is really concentrated, so retention effort can go where it actually matters.

I built this project to work through that question the way I would on the job: clean the data properly, interrogate it in SQL, explore it visually, and end with something a non-technical manager could act on.

## What I worked with

A single dataset of 500,000 customers with signup dates, region, acquisition channel, plan tier, monthly spend, tenure, support tickets, and churn status. It was deliberately messy — the kind of export you get when three systems have been merged and nobody agreed on formatting first.

## Cleaning it (and the mistake that taught me something)

The raw data had all the usual problems: about 9,000 duplicate rows, four different date formats sitting in the same column, spend recorded as "£15.00" in some rows and "35 GBP" in others, five different spellings of each region, and impossible values like negative support tickets.

Two things from the cleaning are worth calling out because they changed how I work.

First, the dates. When I let pandas parse a column mixing UK, US and ISO formats, it silently failed on most rows and quietly turned 70% of my dates into nulls — with no error message. The code "ran fine." It just destroyed most of the column. I only caught it because I checked the null counts after cleaning and the number looked wrong. Now I parse mixed formats explicitly, one format at a time, and I never trust that code which ran without error actually did the right thing.

Second — and this one I'm more proud of — I caught a data problem through the *analysis*, not the cleaning. When I later ranked the highest-value customers who had churned, the list was full of "Basic" tier customers each supposedly paying around £190 a month. That made no sense; Basic is the cheapest plan. Tracing it back, some spend values had been entered ten times too large, and my first cleaning pass had used a flat cap that let the mis-keyed values slip through just under it. I replaced it with a check against what's realistic for each tier, and the genuine high-value churners — real Premium customers — finally surfaced. The lesson stuck: your analysis often exposes the cleaning flaws you missed, so sanity-check results against what should logically be true.

## Digging in with SQL

With clean data in SQL Server, I worked through the business questions in layers — churn rate by channel, revenue by tier, ranking customers within regions using window functions and CTEs, and a channel "value score" that weighs average spend against retention rather than looking at either alone.

One finding surprised me: churn barely moves across acquisition channels — every channel sits between 22.8% and 23.4%. That's a real result, not a boring one. It tells the business that *where* a customer comes from doesn't predict whether they'll stay, so the cause of churn lives somewhere else. That pointed me toward the customer's actual experience rather than their source.

I also used this phase to demonstrate query optimisation properly. On the 500,000-row table, a channel-and-churn query was doing a full table scan — around 7,800 logical reads. Adding a covering index dropped that to 180 reads and cut the query time by over 90%. At this scale, indexing stops being theory and starts being something you can measure.

## The two things that actually drive churn

This is where the story came together. Using K-Means, I grouped customers into four behavioural segments based on spend, tenure and support tickets, then looked hard at what separated the leavers from the stayers.

**Support frustration has a breaking point.** Churn stays flat around 22% whether a customer has raised zero, one, or four support tickets. But once they hit five or more, it jumps to 42% — nearly double. It isn't a gradual slide; it's a cliff. Customers tolerate a few problems, but there's a point where they've had enough and they leave.

**The first six months decide everything.** A third of churn happens in a customer's first six months. Survive that window and churn settles to around 21% and stays there. Early experience is disproportionately where customers are won or lost.

Neither of these is a vague "improve retention" conclusion. They point to two specific, fixable moments: escalate support before a frustrated customer hits their fifth ticket, and invest in onboarding to get customers through those first risky months.

## What I'd tell the business

Stop spreading retention effort evenly. Flag customers approaching five support tickets and reach out before they tip over the edge, and put real effort into the first six months of a customer's life. Channel choice isn't the problem; the customer's experience after they arrive is.

## How it's built

- **Python (pandas)** — the cleaning pipeline, including the tier-aware fix
- **SQL Server** — cohort analysis, window functions, CTEs, and a measured indexing optimisation
- **Excel** — an interactive, slicer-driven dashboard for non-technical users
- **Python (scikit-learn, matplotlib, seaborn)** — customer segmentation and the churn-driver analysis

## Repo structure

```
subscription-analytics/
├── data/          raw and cleaned datasets
├── python/        cleaning and segmentation scripts
├── sql/           analysis queries
├── excel/         interactive dashboard
└── visuals/       charts from the segmentation
```

## A note on the data

The dataset is synthetic, generated for this project, so the relationships in it are ones I built in rather than real customer behaviour. The point of the project isn't the specific numbers — it's the workflow: cleaning messy data honestly, catching my own mistakes, and getting from half a million raw rows to two clear, actionable findings.

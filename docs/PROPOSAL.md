# AIDev-AIOps Project Proposal

**Title:** OpsPulse: AI-Assisted Database Performance Detection and Recovery  
**Course:** AIDev-AIOps Project  
**Author:** Ezana Asfaw  
**Institution:** University of St. Thomas  
**Date:** December 14, 2026

## Problem and objective

A customer-order lookup website can appear functional in development but degrade when it processes many records. This project examines one understandable database performance anti-pattern: filtering on an unindexed column. The objective is to create a working system that combines AI-assisted software development with operational monitoring, an AI-capable incident-analysis agent, human approval, and verified recovery.

## Proposed implementation

The application is a Python web service backed by a SQLite database of 100,000 synthetic orders. It serves a live operator dashboard and records response times. An intentionally missing index on `orders.customer_id` causes the query planner to scan the table. The monitoring component collects latency metrics, computes a 95th-percentile indicator, and reports an anomaly when at least five samples exist and p95 exceeds 25 ms. An optional LLM investigation integration analyzes the measured evidence, and a human operator must approve a proposed `CREATE INDEX` statement before execution.

## AIDev stage

A coding assistant reviews the application while it is being built, including input validation, SQL query safety, connection lifecycle, API responses, and tests. Proposed edits are reviewed rather than automatically merged. Actual prompts and the coding-agent command are preserved in the source repository. The intentional database anti-pattern is not fixed at the development stage because the runtime anomaly is the controlled teaching scenario.

## AIOps stage

After deploying the service locally, generate 20 lookup requests. Record the before-state query plan and metrics, issue an anomaly alert, investigate the missing-index hypothesis using `EXPLAIN QUERY PLAN`, and request a live LLM analysis when API access is available. Inspect the suggestion and enter `APPROVE` to apply a new index. Generate 20 more requests, inspect the query plan, and compare the metrics to demonstrate recovery.

## Demonstration sequence

1. Show the dashboard and health endpoint.
2. Show the unindexed `SCAN orders` query plan.
3. Generate traffic and display the anomaly alert.
4. Show the investigation and, if authenticated, a genuine LLM-generated analysis.
5. Present the manual approval prompt and index change.
6. Repeat the workload and show `SEARCH orders USING INDEX` and NORMAL status.
7. Explain performance improvements, limitations, and production design considerations.

## Expected deliverables

Source and tests on GitHub, a runnable local/Docker deployment, a detailed configuration and agent prompt inventory, reproducible measurements, a final written report with references, and a live classroom demonstration.

## Design rationale and limits

SQLite is used for a low-cost reproducible local performance incident; it is not presented as AWS RDS. The proof of concept prioritizes observable behavior, operational evidence, and change approval rather than cloud cost. A separate connected AI coding agent and successful live model analysis must be demonstrated before claiming those authenticated calls took place.

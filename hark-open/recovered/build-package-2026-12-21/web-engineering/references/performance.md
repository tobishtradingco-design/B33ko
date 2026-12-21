# Performance
## Measure first
Use field data where available and lab data for diagnosis. Identify the slowest critical journey rather than optimizing 
uniformly.
Core Web Vitals targets:
- **LCP**: 2.5 seconds or less at the 75th percentile.
- **INP**: 200 milliseconds or less at the 75th percentile.
- **CLS**: 0.1 or less at the 75th percentile.
## Frontend
- Compress and correctly size images. Prefer modern formats and responsive sources.
- Preload the LCP resource and avoid lazy-loading it.
- Reserve dimensions for images, embeds, and ads.
- Defer non-critical JavaScript and split by route.
- Remove or isolate expensive third-party scripts.
- Cache static assets with content-hashed filenames.
- Avoid large client-side data payloads and waterfalls.
## Backend
- Measure p50, p95, and p99 latency.
- Add indexes for slow queries and verify with query plans.
- Cache computed or remote data with explicit invalidation.
- Use connection pooling.
- Stream large responses instead of buffering.
- Move slow work to background jobs.
- Set timeouts and budget for downstream calls.
## Capacity and load
- Define expected peak traffic.
- Load-test critical endpoints with realistic data and think time.
- Identify the first bottleneck: CPU, memory, connections, locks, or downstream limits.
- Verify autoscaling behavior and cold-start cost.

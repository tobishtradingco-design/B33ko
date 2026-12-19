B33KO KNOWN LIMITATIONS

- Database not configured in production; data APIs return 503 or 401 by design.
- Agents are definitions, not running services. No agent is OPERATIONAL.
- Discovered repositories are unverified; categories come from name heuristics.
- Offensive security repositories in the list are reference only; B33KO security agents are defensive and act only on authorised infrastructure.
- Production security tests hit the live deployment rather than the commit under test.
- Rate limiting is per serverless instance.
- Mascot 941959.png not supplied.

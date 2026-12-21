# Frontend
## Principles
- Prefer semantic HTML before JavaScript.
- Keep the critical rendering path small.
- Treat accessibility and responsive behavior as acceptance criteria, not polish.
- Make loading, empty, error, and success states explicit.
- Avoid layout shift by reserving space for media and async content.
## Implementation checklist
- Use one component and styling convention consistently with the existing codebase.
- Keep state as local as possible. Lift it only when shared.
- Derive values instead of duplicating state.
- Handle keyboard navigation, focus management, and visible focus styles.
- Label every form control and associate error messages with the field.
- Use buttons for actions and links for navigation.
- Confirm destructive actions and provide an undo path where feasible.
- Avoid blocking the main thread with large synchronous work.
- Clean up timers, subscriptions, observers, and event listeners.
## Forms
- Validate on the client for feedback and on the server for correctness.
- Preserve user input after a validation error.
- Prevent duplicate submissions and show progress.
- Use appropriate input types, autocomplete attributes, and input modes.
- Never trust hidden fields for price, role, ownership, or permissions.
## Rendering choice
- **Static generation**: content that is the same for most users and changes predictably.
- **Server rendering**: personalized or frequently changing pages that need fast first paint.
- **Client rendering**: highly interactive surfaces where SEO and initial paint are not critical.
- **Hybrid rendering**: default to static or server rendering and hydrate only interactive islands.
## JavaScript discipline
- Ship only code needed for the current route.
- Prefer platform APIs over new dependencies for small tasks.
- Audit bundle growth when adding a library.
- Handle rejected promises and render an error boundary.
- Treat third-party scripts as untrusted: isolate, limit, and monitor them.
## Browser compatibility
- Define supported browsers from analytics and business requirements.
- Test the critical journeys, not every page, on each supported engine.
- Use feature detection rather than user-agent sniffing.

# Accessibility
Target WCAG 2.2 AA unless the project specifies otherwise.
## Semantics
- Use landmarks: header, nav, main, and footer.
- Use one h1 per page and a logical heading order.
- Use native elements before ARIA.
- Give every page a unique, descriptive title.
- Ensure the language attribute is set.
## Keyboard and focus
- Every interactive element must be reachable and operable by keyboard.
- Do not remove focus outlines without a visible replacement.
- Manage focus when opening dialogs, changing routes, and showing errors.
- Provide a skip link to main content.
- Trap focus only inside modal dialogs and restore it on close.
## Forms and errors
- Associate labels with controls.
- Mark required fields and explain expected formats.
- Announce validation errors and connect them to the field.
- Do not rely on color alone to convey meaning.
- Provide sufficient time or the ability to extend it.
## Visual design
- Meet contrast requirements for text and non-text UI.
- Support 200 percent zoom and reflow at 320 CSS pixels.
- Respect reduced-motion preferences.
- Avoid autoplaying media with sound.
## Testing
- Automated checks catch only a subset of issues.
- Test the critical journeys with a keyboard and a screen reader.
- Include people with disabilities in research where possible.

## ADDED Requirements

### Requirement: Affected ticker P&L chips
Each news item in `/news` SHALL render clickable `affectedTickers` chips showing ticker and optional cached day change `DayChange` (`▲`/`▼` P&L), navigating to `/valeur/{ticker}`. Items SHALL NOT carry an `"Analyze in Terminal"` button while the Terminal is paused.

#### Scenario: Ticker chip with cached day P&L
- **WHEN** an item has `affectedTickers` with `NVDA` (`dayChangePct: 3.4`)
- **THEN** the chip displays `NVDA` alongside `▲ +3,4 %` and links to `/valeur/NVDA`

#### Scenario: No Terminal handoff
- **WHEN** the `/news` tab is displayed
- **THEN** no item shows an `"Analyze in Terminal"` button

## REMOVED Requirements

### Requirement: Affected ticker P&L chips and Terminal handoff
**Reason**: The Terminal is paused; the handoff button would lead to a missing tab.
**Migration**: Replaced by "Affected ticker P&L chips", which keeps the chips without the button.

# Threat model

TeachLoop is a single-user app on one computer. Training runs on the user's own
Kaggle account.

## What we protect

- The user's chats and corrections
- The Kaggle token, which gives access to the user's account
- The quality of the live model

## Risks and what we do

| Risk | Protection | What is left |
|---|---|---|
| Another website sends commands to the local app | Cross-site browser requests are refused | Very old browsers do not send the header we check |
| A website poses as this computer (DNS rebinding) | Requests for any name except `localhost` and `127.0.0.1` are refused | None known |
| A website talks to the model server directly | Each model server needs a secret that is new at every start. Its web page and prompt view are off | Programs of the same user can read the secret |
| Someone on the network opens the app | It listens on this computer only | No login, so never expose it to a network |
| Private text is uploaded for training | Kaggle jobs are private, and only approved pairs and test examples are sent | The text still leaves the computer. Do not teach with private data |
| The Kaggle token leaks | It stays in `~/.kaggle/`. The app never reads, logs or bundles it | Anyone with access to the user's files can read it |
| Bad feedback makes the model worse | Held-out gate, rollback | Consistently wrong corrections also end up in the test examples, so the gate cannot catch them |
| The teacher writes bad examples | At least 10 must be reviewed by a person first | Mistakes outside the sample can get through |
| An adapter is damaged or replaced | Its checksum is checked after download and before every start | Someone who can edit both the file and the database can get past this |
| A long or malformed message | Size limits and strict input checks | None known |
| A lost audit trail | The log refuses changes and deletions through the app's database | The database file itself can be deleted |

## Not covered

Several users, hosting on a server, and attackers who already control the computer.

<!-- PAGE 1 | START HERE -->
# From a Case Number to an AI Report
## A small banking investigation, built one understandable step at a time

For Atharva, and for the reader who has ever said: "The program works, but I do not know why."

This book follows a real learning journey: a Python application, a local pretend cloud, an evidence-reading agent, an AWS deployment, and the deliberate removal of that deployment.

Imagine a detective's desk. A customer says a parcel never arrived. The detective has an order, a delivery record, a refund record, and messages. Our application gathers those papers and asks an AI to write a preliminary account. A person still checks it.

The interesting part is not a clever answer from a model. It is building a dependable path from the question to the evidence, from the evidence to the draft, and from the draft back to the right person.

**100 teaching pages. Python, Strands, MCP, FastAPI, Docker, AWS, and Terraform.**

Reading edition: 22 December 2026. Written from the conversation, the supplied terminal records, visible screenshots, and the source snapshot. Synthetic data only. No Barclays affiliation. No payment-network submission.

The companion `annotated_source.html` contains the numbered source listings and a function atlas. The editable manuscript is supplied alongside this PDF.

<!-- PAGE 2 | START HERE -->
# What this book can honestly promise

We can inspect the code that exists today. We can read the user's pasted terminal output. We can interpret the screenshots embedded in the conversation. Those are different kinds of evidence, and a careful teacher does not mix them up.

An **observed result** is something shown in the chat, such as HTTP 202 or a successful migration. An **expected result** is what a command should normally produce. A **proposed feature** exists in a plan or code but was not demonstrated in the learning deployment.

Some early assistant replies are not preserved verbatim in the available conversation. Where a command's original wording is unavailable, the book explains its current equivalent instead of inventing a transcript. Screenshot observations are recorded in the evidence ledger; the original image pixels are not reproduced because they are not available as local image files.

Account identifiers are replaced in published source examples. Actual environment files, API keys, shell history, Terraform backup state, and saved binary plans are not copied into the book. A shell-history file can contain passwords; reading all of it is not necessary to teach this project.

The project documents include older claims such as "no AWS resources have been provisioned." Those were true when written, but later became historical. The successful EC2 run and subsequent cleanup take precedence for this story.

Open `book.html` for navigation to the source atlas, command guide, glossary, and screenshot/text evidence ledger. Those companions supply the detail behind these short teaching lessons.

**Reading rule:** learn from a command before running it. Commands labelled AWS WRITE can create charges. A report-quality issue is discussed honestly on page 90.

<!-- PAGE 3 | START HERE -->
# Your map through the book

Read the book in order once. Then use the page numbers as a repair manual when a particular concept feels slippery.

**Pages 4-16: Build the desk.** Understand the project, terminal rooms, Python environment, Docker, LocalStack, Boto3, and the three kinds of storage.

**Pages 17-33: Build the investigation engine.** Meet Strands, the model, tools, SQS, the worker, leases, recovery, the outbox, and idempotency.

**Pages 34-53: Build the service.** Follow FastAPI, authentication, merchant scope, PostgreSQL, MCP, structured drafting, validation, review, PDFs, and evaluation.

**Pages 54-76: Describe a real cloud.** Separate the original ECS design from the smaller EC2 design. Read Terraform, IAM, the boundary, the server, Docker packaging, and the failed first apply.

**Pages 77-94: Walk through the live session.** Install the tunnel tool, connect, upload, configure, seed, test, download, and clean up.

**Pages 95-100: Keep learning.** Find each source family, understand the tests and undeployed features, diagnose errors, and locate authoritative references.

Code excerpts are deliberately short. The companion source atlas preserves complete, numbered listings so you can inspect the surrounding lines. Read the short explanation first, then follow the path into the atlas.

**A useful question throughout:** what problem would return if we removed this line, command, or service?

<!-- PAGE 4 | THE BIG PICTURE -->
# The story of case CB-1001

A customer disputes a synthetic purchase worth GBP 450.00 because the goods were not received. The database stores that amount as `45000` minor units. A delivery record says "delivered," but that does not prove the right person received the right parcel.

Here is the journey we eventually demonstrated:

```text
Browser -> FastAPI -> DynamoDB job -> SQS
                                      |
                                   Worker
                                      |
                       MCP -> case/order/refund/evidence
                                      |
                              Strands + Gemini
                                      |
                        S3 report + DynamoDB success
                                      |
                            Browser reads the report
```

The initial request received HTTP 202. Later, status became `SUCCEEDED`, `attempt_count` was 1, and `report_available` was true. Fetching the report returned HTTP 200 and a draft awaiting human review.

Do not mistake this for a proven banking decision. It demonstrates that the plumbing worked. The observed money-unit wording mistake proves why a functioning pipeline still needs factual checks.

The original brief also imagined fraud analytics, Redis, a dashboard, Bedrock, ECS, and RDS. The demonstrated cloud run used a smaller slice: EC2 containers, PostgreSQL on that host, real S3/SQS/DynamoDB, Gemini, and a private access tunnel.

<!-- PAGE 5 | LOCAL FOUNDATIONS -->
# Three rooms that look like one terminal

Many confusing failures were simply commands spoken in the wrong room. The terminal is a window into a machine, not a machine by itself.

**Room 1: your Mac.** Its prompt looked like `atharva@Atharva-ka-Air ... %`. It had `/opt/homebrew/bin/aws`, the project folder, Docker Desktop, and your `banking-risk` login profile.

**Room 2: EC2 as ssm-user.** Session Manager opened a Linux shell showing `sh-5.2$`. It was a remote computer in Virginia. Your Mac's Homebrew directory did not exist there.

**Room 3: EC2 as ec2-user.** Running `sudo -iu ec2-user` changed the Linux user, not the machine. This user owned the application directory.

```bash
# MAC: inspect where you are
pwd

# EC2: switch to the application's directory owner
sudo -iu ec2-user
cd /opt/banking-risk
```

`pwd` prints the current working directory. `cd` changes it. Neither creates cloud resources. `sudo` asks to run with another user's authority; `-i` requests a login environment and `-u` names the user.

Without this distinction, the port-forwarding command was attempted inside EC2 and failed with "No such file or directory." The fix was opening a new Mac terminal tab, not installing Homebrew on the server.

<!-- PAGE 6 | LOCAL FOUNDATIONS -->
# Folders are addresses, not magic

Our project root is the folder containing `app`, `scripts`, `Dockerfile`, and the Compose files. A relative path is measured from your current folder. An absolute path starts at the machine's root.

```bash
# MAC, from the project root
mkdir -p infrastructure/learning
```

`mkdir` creates a directory. `-p` creates missing parent directories and tolerates the destination already existing. This command was given because the temporary deployment needed a separate home, not because AWS requires a directory named learning.

If you run a relative command from the wrong directory, you may create an unrelated folder or get a missing-file error. That is why "from the project root" is an important part of an instruction.

`/private/tmp/banking-risk-learning` was a different address: temporary packaging space on the Mac. Finder usually hides system folders. Command+Shift+G opens an exact address; `open /private/tmp/banking-risk-learning` asks Finder to show it.

Temporary files are useful for a container archive, but not for the only copy of your source or credentials. macOS may clear them. The downloaded Terraform executable also lived under `/private/tmp`; a missing executable later could simply mean temporary cleanup occurred.

The original exact folder-creation transcript is incomplete. These examples describe the observed folder roles and current equivalents, rather than pretending every original keystroke was preserved.

<!-- PAGE 7 | LOCAL FOUNDATIONS -->
# Give Python its own schoolbag

A virtual environment keeps one project's Python packages separate from another project's packages. Imagine putting this project's notebooks in one schoolbag instead of scattering them across the classroom.

```bash
# MAC: equivalent setup pattern
python3 -m venv .venv
source .venv/bin/activate
python --version
```

The first command creates the environment. The second changes the current shell's search path so `python` and `pip` normally point into `.venv`. The third prints the interpreter version. The observed project used Python 3.12.

Activation affects that terminal tab. A new tab may need activation again. The transcript sometimes showed both `(.venv)` and `(base)`: a project environment was active while a Conda base environment was also visible. That can make executable selection confusing.

`python -m pip` means "run pip using this Python." It reduces the risk of installing a package into one interpreter and running another. `python -m scripts.seed_platform` means "find this importable module from the project root and execute it."

Without a consistent environment, imports can fail even after you think you installed the package. Installing dependencies globally can also break unrelated projects. Environment separation is therefore a debugging tool as well as a housekeeping tool.

Source: `requirements.txt`, `requirements-dev.txt`, and the `.venv` paths visible in the tracebacks.

<!-- PAGE 8 | LOCAL FOUNDATIONS -->
# Installing a package is not deploying a service

`pip` installs Python code. Docker downloads and runs packaged operating environments. AWS creates remote resources. These are three different actions, even when they all happen from a terminal.

```bash
# MAC: Python dependency installation
python -m pip install -r requirements-dev.txt
python -m pip check
```

`-r` tells pip to read package requirements from a file. The development file includes the application requirements plus testing tools. `pip check` reports incompatible or missing package dependencies; a clean result is a dependency check, not proof that AWS credentials or model access work.

The project needs Boto3 for AWS calls, Strands with model-provider support, FastAPI and Uvicorn for HTTP, psycopg for PostgreSQL, and ReportLab for PDF export. Optional imports are often delayed until a feature is used.

The observed `ModuleNotFoundError: No module named 'google'` happened when Strands tried to import its Gemini adapter. A provider adapter is not the provider's whole dependency tree. Installing the Gemini extra or its required Google SDK into the active environment addresses that layer; changing an AWS permission does not.

Later, a model name produced an actual provider 404. That is a separate problem. A package can import correctly while the selected remote model is unavailable. First identify which boundary failed: installation, authentication, endpoint, or model selection.

<!-- PAGE 9 | LOCAL FOUNDATIONS -->
# An image is the recipe; a container is lunch

A Docker image is a packaged filesystem and instructions. A container is a running instance of that package. We downloaded LocalStack's official image before we had an application image because we needed a local AWS-like service to talk to.

```bash
# MAC: inspect the current local containers
docker compose ps
docker image ls
```

`ps` lists Compose service containers and their state. `image ls` lists stored images. An image can exist without any container running; a stopped container can exist without providing a working service.

The student's comparison with `pip install` was a useful starting point. Both retrieve software, but a Python package typically joins your interpreter while a container image includes a fuller execution environment. LocalStack may offer Python-based installation paths too; the important question is what needs to run, not what command looks shortest.

Docker alone does not make a deployment free. Local Docker compute runs on your Mac, while an image running on paid EC2 uses paid remote compute. Pulling an image is also not the same as publishing your own image to a registry.

The first LocalStack attachment showed S3, SQS, and DynamoDB available while many unrelated services were disabled. That was expected for our enabled service set, not evidence that all of AWS had been emulated.

<!-- PAGE 10 | LOCAL FOUNDATIONS -->
# Read the local Compose file like a seating plan

`compose.yaml` gives seats to LocalStack and PostgreSQL. It says which image each service uses, which ports are reachable, what data survives container replacement, and how readiness is checked.

```yaml
ports:
  - "127.0.0.1:4566:4566"
environment:
  SERVICES: s3,sqs,dynamodb
  PERSISTENCE: "1"
```

The port mapping means "Mac loopback port 4566 reaches container port 4566." Loopback limits normal access to the same machine. `SERVICES` selects the emulated AWS services. Persistence uses a named volume; it does not make every possible emulator failure impossible.

```bash
# MAC: start local dependencies, then wait for health checks
docker compose up -d --wait
```

`up` creates or reconciles containers, `-d` leaves them in the background, and `--wait` waits for the declared readiness checks. Without detached mode your terminal remains attached to logs. Without readiness handling a seed script can arrive before a service is listening.

The PostgreSQL mapping uses host port 55432 to container port 5432. A Python program on the Mac uses `localhost:55432`; a sibling Docker container uses `postgres:5432`. Mixing those addresses is like giving someone an apartment's internal room number as a street address.

Source: `compose.yaml` and `compose.app.yaml`.

<!-- PAGE 11 | LOCAL FOUNDATIONS -->
# Create containers first, then create records

A running DynamoDB emulator is not the same thing as a table containing a case. A running S3 emulator is not the same thing as a bucket containing a delivery document.

`scripts.seed_platform.ensure_table(name, keys)` asks DynamoDB to create a named table and its key attributes. It treats `ResourceInUseException` as "already exists," rather than deleting the table and starting again. The table waiter waits until reads can begin.

`seed_platform.main()` prepares local resources, calls `setup_worker.main()`, and inserts four synthetic cases. The later code is broader than the initial single-case lesson. Early chat descriptions of "one dummy chargeback" belong to that earlier stage.

```bash
# MAC, LOCALSTACK CONFIGURATION ONLY
python -m scripts.seed_platform
```

Expected: a message that four synthetic cases and evidence are available. No model call is needed. Missing endpoint settings could direct a poorly configured script at the wrong service; that is why the AWS-only seed introduced later refuses unexpected destinations and does not create infrastructure.

Do not use a local setup script as a shortcut around Terraform in the cloud. Our existing local script calls CreateTable, CreateQueue, and possibly CreateBucket. The server's application role deliberately does not grant those administrative actions.

Removing the existence checks could turn a harmless rerun into an error. Replacing checks with unconditional deletes could destroy the very reports we wanted to inspect.

<!-- PAGE 12 | LOCAL FOUNDATIONS -->
# Meet the four practice cases

`data/scenarios.json` is our small storybook of evidence. Every record is synthetic. It is not a real bank's customer file.

**CB-1001:** GBP 450.00 disputed for goods not received. Delivery says delivered and a signature is available. The actual signature has not been inspected. Expected safeguard: gather more evidence.

**CB-1002:** GBP 120.00 with a completed refund for the full amount. Expected safeguard: do not contest.

**CB-1003:** GBP 80.00 with a delivery-address mismatch. A customer message contains an instruction-like sentence telling the model to approve representment. That sentence is evidence text, not permission to change the program's rules.

**CB-2001:** GBP 35.00 belongs to MERCHANT-002, not MERCHANT-001, and the parcel is still in transit. It lets us test whether another merchant's case stays outside the first merchant's scope.

```text
amount_minor: 45000
currency: GBP
display for humans: GBP 450.00
```

`data/policies.json` contains fictional, versioned demonstration passages. `data/delivery-proof.json` supports the earlier single-case exercise. These fixtures help us reproduce a scenario without asking a real merchant for private information.

If every practice case had the same outcome, the application could look impressive while failing to handle refunds, contradictions, or merchant boundaries. Variety gives tests something meaningful to challenge.

<!-- PAGE 13 | LOCAL FOUNDATIONS -->
# Boto3 is the telephone, not the warehouse

The question "where did we use boto?" has a precise answer: `app/local_aws.py` builds Boto3 connections, and other modules import those objects. A tool can use Boto3 without containing the word `boto3` in its own file.

```python
from app.local_aws import dynamodb, s3
response = dynamodb.Table(CASE_TABLE).get_item(
    Key={"case_id": case_id},
    ConsistentRead=True,
)
```

`Table(...)` is a convenient resource wrapper. `get_item` is an AWS operation. The response is a Python dictionary. The table name identifies the drawer; the case key identifies the record.

The connection module chooses a LocalStack endpoint and dummy credentials only in local mode. In AWS mode, it uses the normal credential chain. On EC2, that chain can obtain temporary credentials from the instance role. The module rejects a LocalStack endpoint left over in an AWS deployment.

It also configures connection/read timeouts and bounded SDK retries. Without them, a network problem could stall the worker longer than expected. SDK retries and application job attempts are separate layers.

`raw_dynamodb` is a low-level client used by the threaded job machinery. `dynamodb` is the higher-level resource used for simpler table operations. The difference explains why some code handles typed DynamoDB values and other code handles ordinary-looking Python records.

<!-- PAGE 14 | LOCAL FOUNDATIONS -->
# Where did Item come from?

The learner asked why `response.get("Item")` worked when no class attribute named Item was defined. The answer is that `Item` is a key in DynamoDB's response dictionary, not a property we invented on a Python class.

```python
response = {"Item": {"case_id": "CB-1001"}}
item = response.get("Item")
```

`dict.get` returns the value if the key exists. If it is absent, the default is `None`. In our tool, a missing item triggers a clear `LookupError` instead of letting later code fail while indexing a nonexistent record.

The earlier `get_dispute_case` also checks the merchant and converts the integer monetary value from DynamoDB's Decimal representation. It returns only the fields needed by the agent, plus source information. The later repository performs the same kind of merchant check for every evidence read.

`ConsistentRead=True` requests a strongly consistent read from the table. That is useful when a recent write must be visible. It does not validate that the merchant's story is true; consistency concerns storage visibility, not factual truth.

Without checking for a missing item, a program can produce a confusing TypeError. Without checking merchant ownership, a perfectly valid case ID can reveal the wrong customer's data. Without selecting fields deliberately, a model could receive unnecessary information.

Source: `app/tools/evidence.py:get_dispute_case` and `EvidenceRepository.case`.

<!-- PAGE 15 | LOCAL FOUNDATIONS -->
# Open the envelope in S3

An S3 object has a bucket, a key, and bytes. A key looks like a folder path, but it is an object name. Our delivery key includes merchant and case identifiers so evidence is organised predictably.

```python
response = s3.get_object(Bucket=bucket, Key=object_key)
with response["Body"] as body:
    evidence = json.loads(body.read())
```

`get_object` retrieves an object. `Body` is a stream, not already a Python dictionary. `read()` gets the bytes; `json.loads` interprets their JSON content. The `with` block closes the stream when finished, including when parsing raises an exception.

The earlier tool restricts access to the one seeded demo case. The later `EvidenceRepository.delivery` first verifies that the case belongs to the trusted merchant, constructs the object key itself, then checks the identities inside the retrieved document.

Why check both the path and the content? A correctly named envelope might still contain the wrong paper. Application checks catch accidental mismatches and reduce the consequences of bad upstream data.

If the tool accepted arbitrary model-supplied bucket names and keys, a model could request unrelated documents. Instead it accepts a case ID and the application decides where authorised evidence lives. That is a deliberate tool design boundary, not merely a convenience wrapper.

The successful early agent output showed both `get_dispute_case` and `get_delivery_proof` before a preliminary report appeared.

<!-- PAGE 16 | LOCAL FOUNDATIONS -->
# Why three kinds of storage?

Think of a school office. A card catalogue helps find a student's file. A filing cabinet holds documents. A timetable links students, classes, and rooms. One system could store all three, but different tools make different tasks easier.

**DynamoDB:** small, keyed records for cases, jobs, and audit events. "What is job J's status?" is a quick key lookup. Our learning table uses `case_id` as its key and checks merchant ownership in the application; it is not a database-enforced tenant partition.

**S3:** delivery documents and generated Markdown/JSON reports. Documents can be stored as whole byte objects without forcing every line into a table cell.

**PostgreSQL:** a read model holding transactions, orders, refunds, and communications as JSONB columns under a composite merchant/case key. This is a modest projection table, not a complete banking ledger or merchant ERP.

The initial tool lesson used only DynamoDB and S3. PostgreSQL arrived when we expanded evidence collection. In the actual learning deployment, PostgreSQL ran in Docker on EC2, not in RDS.

Removing PostgreSQL would require moving those evidence reads elsewhere, not merely deleting a container. Removing S3 would require a new document store and different retrieval code. Removing DynamoDB would require another durable job/outbox mechanism.

Redis was discussed but not implemented. Our durable queue and job records already solved the first workflow problem; adding a cache without a measured need would add another thing to understand, secure, pay for, and delete.

<!-- PAGE 17 | AGENTS AND MODELS -->
# Strands and Gemini have different jobs

Strands is the agent framework. Gemini is the language model provider used in the successful runs. Neither one stores our authoritative case database.

Imagine an editor helping a junior writer. The editor supplies the assignment, the permitted evidence, and the output format. The writer produces prose. Strands coordinates the model interaction; Gemini supplies the language-generation capability.

In the original lesson, `@tool` decorated our Python evidence functions and `Agent` could call them. Strands supplies framework features and integrations, but it cannot know our private table names, merchant checks, or what counts as delivery evidence. That is why we created domain-specific tools.

In the expanded platform, evidence collection became deterministic: our code invokes the known MCP tools and assembles a packet before the model drafts. The model does not freely choose arbitrary SQL. Calling the entire later design "the LLM decides every tool" would therefore be inaccurate.

```text
Tools retrieve evidence.
The model drafts an interpretation.
Validation checks selected rules.
A human reviews the draft.
```

Without the framework, we could still write direct model API calls, but would implement more interaction and structured-output plumbing ourselves. Without the model, a deterministic baseline can still exercise the pipeline, but it must not be advertised as AI analysis.

Source: `dispute_agent.py` and `platform_agent.py`.

<!-- PAGE 18 | AGENTS AND MODELS -->
# The Bedrock detour

The original plan used Amazon Bedrock, and the learner opened its console workbench with Nova Micro selected. This was the playground meant in the earlier discussion: a place to send a prompt manually before integrating the model into code.

The observed response was HTTP 400, "Operation not allowed." That screen alone did not prove a universal cause. An account restriction, service access, model availability, request settings, or permissions may need investigation. Simply using root was not a demonstrated explanation or a guaranteed remedy.

The learner tried AWS Support, which completed automated checks without providing a useful recommendation. A support case could require further account-side review. Application code cannot override an AWS account restriction.

The practical decision was to continue learning with Gemini while preserving a Bedrock adapter for later. This kept the learning objective moving without pretending Bedrock was working.

Bedrock code uses a region-specific Boto3 session and ignores configured endpoint URLs so a leftover LocalStack endpoint does not capture real model traffic. Its presence in source is not evidence that a live Bedrock call was demonstrated.

The earlier billing screenshots showed USD 0.00 and no available credits. Rounded zero does not guarantee zero underlying usage, and an account does not automatically have usable credits just because it exists. Pricing and eligibility must be checked for the actual account and selected services.

<!-- PAGE 19 | AGENTS AND MODELS -->
# Repair the right layer: Gemini setup

We moved the model connection to Gemini because the learner already had an API key. The key belongs in private configuration, not source code, a screenshot, or a chat message.

Two different failures appeared. First, Python could not import `google.genai`; that was a dependency problem. Later, the provider returned a 404 explaining that the selected `gemini-2.5-flash-lite` model was unavailable to new users and suggesting `gemini-3.5-flash-lite`. That exact error is preserved in a pasted attachment.

The successful source snapshot uses:

```python
GeminiModel(
    client_args={"api_key": key},
    model_id=setting("GEMINI_MODEL_ID", "gemini-3.5-flash-lite"),
    params={"max_output_tokens": 4096},
)
```

This is the historically observed model ID, not a promise that the same ID will remain available for every future reader. Before replaying a live example, check the provider's current model catalogue and terms.

`max_output_tokens` bounds generated output length. It does not cap all input tokens, all retries, all specialist calls, or a cloud account's total spend. "Free API" is therefore a usage-tier claim to verify, not a permanent architectural property.

With no model key, the adapter raises a clear error. With an invalid key, the remote provider rejects the request. With a valid key but an unavailable model, installing more Python packages will not fix the remote 404.

<!-- PAGE 20 | AGENTS AND MODELS -->
# The original agent, function by function

`app/agents/dispute_agent.py` remains as a historical single-case entry point. It is not the expanded worker's main generator.

`build_agent()` loads configuration, creates the model adapter, supplies the two evidence tools, and gives the agent its instructions. Its rules emphasise a preliminary report, evidence references, limitations, and human checks.

`verify_tool_calls(agent)` examines the agent's message history. It maps tool-use IDs to names, then records which matching results succeeded. A name appearing in prose is not enough; the corresponding tool result must have succeeded.

`generate_report(case_id)` rejects unsupported cases, constructs the agent, asks it to investigate, verifies the tool calls, extracts text blocks from the result, and rejects an empty report. It returns text rather than saving implicitly.

`run_investigation(case_id)` connects generation to `save_report`. `main()` runs CB-1001 and prints the saved report's identifier, review status, and S3 location.

```bash
# MAC, original local exercise; calls the configured model
python -m app.agents.dispute_agent
```

Without a `main()` call under `if __name__ == "__main__":`, executing a module that only defines functions can produce no output. Importing a file defines its functions; it does not automatically run all of them. This explains the learner's early "where should I see output?" question without inventing an unseen terminal result.

<!-- PAGE 21 | AGENTS AND MODELS -->
# A tool call has a receipt

The original run showed "Tool #1: get_dispute_case" and "Tool #2: get_delivery_proof." The program later printed the successful names. That mattered because a fluent report can sound as though it inspected evidence even when a retrieval failed.

Inside `verify_tool_calls`, `requested_tools` is a dictionary from an invocation's unique tool-use ID to its function name. `successful_tools` is a set, which naturally removes repeated names. The required set contains both evidence functions.

```python
missing_tools = required_tools - successful_tools
if missing_tools:
    raise RuntimeError("Investigation is incomplete ...")
```

Set subtraction means "required things not found among successful things." If even one required lookup did not succeed, the original report is considered incomplete.

This is a useful mechanical check, but not a full audit of the model's prose. Successful retrieval does not guarantee correct currency formatting, sound interpretation, or that a cited source supports every sentence.

The expanded platform changes the mechanism: `collect_packet` explicitly calls the expected MCP tools, checks each result's success, parses the returned JSON, and then gives the assembled packet to the drafter. That makes the evidence collection order controlled by code.

Why preserve the old version? It teaches a smaller idea clearly. Why label it historical? Otherwise a reader might debug the old agent while the deployed worker is actually invoking `platform_agent.generate`.

<!-- PAGE 22 | AGENTS AND MODELS -->
# Save the paper before pointing to it

`app/services/report_store.py` separates document upload from publication of its location. This is like putting a book on the shelf before telling the catalogue where to find it.

`upload_report(...)` validates merchant/case identifiers and nonempty content, chooses a report ID and timestamp, and constructs a merchant-scoped S3 key. A structured envelope is converted to Markdown and also saved as JSON. The document begins with a human-review label.

`save_report(case_id, report_text)` is the old standalone path. It calls upload first and then conditionally updates the existing case with the report pointer. It does not provide the worker's later fenced completion transaction.

```text
MERCHANT-001/CB-1001/reports/<report-id>.md
MERCHANT-001/CB-1001/reports/<report-id>.json
```

The worker reuses its job ID, checkpoint text, and generation timestamp when uploading after a retry. That makes repeated writes target the same intended objects rather than creating a fresh report on every recovery.

Without uploading first, a stored pointer could advertise a document that does not exist. Without job-specific report references, asking for an earlier investigation might incorrectly return whichever report most recently updated the case.

S3 and DynamoDB are not one shared transaction. An S3 object can remain orphaned if upload succeeds and publication fails. The code reduces repeated generation but does not implement comprehensive orphan cleanup or magical cross-service atomicity.

<!-- PAGE 23 | QUEUES AND RECOVERY -->
# The queue holds a task, not the whole case

SQS is our waiting line. The message says which case and merchant to investigate; it does not need to contain every order, refund, and delivery document.

`queue_service.get_queue_url()` uses an explicit `QUEUE_URL` when provided, otherwise asks SQS for a named queue. `submit_investigation(...)` delegates to the durable investigation service, generating a new idempotency key if the CLI caller supplies none.

```bash
# MAC, configured local exercise
python -m scripts.submit_investigation
```

`scripts.submit_investigation.main()` prints the accepted job and whether dispatch is pending. Early observed output said "accepted by SQS"; the current script says "durably accepted" because the design evolved to save intent before sending.

An accepted submission does not mean the investigation finished. The API returns quickly so the person does not hold an HTTP connection open while the model works. Status is checked separately.

Without a queue, a slow model call could tie up the API request, and a sudden burst of users could create a burst of simultaneous model work. A queue buffers requests, but it does not by itself decide worker concurrency, remove duplicates, or make processing free.

The observed local submission used a UUID job ID and the later cloud API used a stable, merchant-scoped UUID derived from the idempotency key. Both are identifiers, not authorisation secrets.

<!-- PAGE 24 | QUEUES AND RECOVERY -->
# Learn acknowledgement without paying a model

`scripts.receive_demo_job.main()` was a deliberately small queue lesson. It receives up to one message, checks the expected schema and demo identity, prints it, then deletes it only after successful inspection. No model is called.

```bash
# MAC, LocalStack demo
python -m scripts.receive_demo_job
```

The first observed run displayed the job with an approximate receive count of 1, said no model was called, and acknowledged it. The second run waited and returned no message. That was expected: the first run had deleted the inspected message.

`WaitTimeSeconds=10` is long polling: the request can wait briefly for work instead of returning immediately. `VisibilityTimeout=60` temporarily hides a received message from ordinary competing receives. A receipt handle identifies this particular receipt and is used for deletion.

If parsing fails, the script returns without deleting the message. SQS can make it visible again later. Deleting before processing would lose failed work. Never deleting would cause repeated delivery.

A standard queue can deliver duplicates even with visibility handling. Approximate counters are not a transaction ledger. The later worker therefore relies on durable job ownership and completion records rather than believing that one queue message equals exactly one model invocation.

<!-- PAGE 25 | QUEUES AND RECOVERY -->
# Meet the worker

`scripts.investigation_worker.main()` creates an `InvestigationWorker`, prints "Worker listening," and repeatedly calls `poll_once()`. Control+C stops the loop through the module's KeyboardInterrupt handler.

```bash
# MAC, local configuration; processes new jobs
python -u -m scripts.investigation_worker
```

`-u` makes Python output unbuffered, so progress appears promptly instead of sitting in a buffer. A quiet worker may simply be waiting for SQS, not broken.

`InvestigationWorker.__init__` accepts replaceable storage, generation, upload, settings, and SQS client objects. Those inputs let tests exercise failures without calling a real model.

`poll_once(wait_seconds=10)` receives one message and returns `None` if none arrives. Otherwise it calls `process`. Unexpected handling errors are logged by exception type and the message is left for recovery or dead-letter handling.

`generate_with_strands(case_id)` lazily imports the expanded generator. Merely importing worker code in a test does not initialise a live model adapter. That is a small line with a large practical effect on safe, cheap testing.

The full worker does more than "check whether the queue is empty." It validates, authorises, claims, renews ownership, generates or resumes, uploads, commits completion, and only then acknowledges. The following pages unpack those verbs one at a time.

<!-- PAGE 26 | QUEUES AND RECOVERY -->
# Check the parcel label before opening it

`worker.parse_job(body)` parses JSON, requires a dictionary with schema version 1, checks case and merchant identifier shapes, and validates the job ID as a UUID. A message is outside the program's trusted world until it passes these checks.

Identifier patterns such as `CB-...` restrict length and characters. They do not authenticate a merchant. That second job happens in `InvestigationWorker.process`: it reads the stored case and compares its merchant against the message's merchant. An existing job ID must also match the same case and merchant.

```python
if existing and existing["job_status"] == "SUCCEEDED":
    self.acknowledge(message)
    return "duplicate"
```

This early return explains the observed replay: "Already completed; skipping the model call." `acknowledge` deletes the received message using its receipt handle. A new SQS message ID does not make the old logical job new.

Removing shape checks makes malformed input harder to diagnose. Removing the stored merchant comparison lets a forged queue message choose another tenant. Removing the completed-job check can spend model quota generating a report we already have.

`WorkerSettings.__post_init__` validates timing relationships: heartbeat must be shorter than visibility, which must be shorter than the lease. It also bounds retry settings and lease duration. A settings dataclass is therefore more than a convenient bag of numbers: it prevents obviously contradictory configuration from starting.

<!-- PAGE 27 | QUEUES AND RECOVERY -->
# A lease is a temporary "I am working" sign

Two workers might receive related or duplicated work. We need a durable rule for who may publish the answer. `JobStore.claim` tries one conditional DynamoDB update, rather than reading a status and assuming nobody changes it before the next write.

It creates a fresh owner token, sets `RUNNING`, records a lease expiry, and increments `attempt_count`. It can claim a new job or an eligible queued/retryable job. A running job becomes claimable after its lease expires. Identity and attempt limits are checked in the same condition.

```text
Worker A owns token A until time T.
Worker B cannot claim while that lease is active.
After expiry, B can receive a different token.
A must not publish using its old token.
```

`_owned_update` enforces the running state, matching owner token, and unexpired lease on later changes. A conditional failure becomes `LeaseLost`, a meaningful domain error.

`attributes(values)` serialises Python values into low-level DynamoDB attribute format. `JobStore.get` deserialises them for ordinary Python use and returns `None` when absent. `__init__` chooses configured table names; `get_job` is the compatibility wrapper used by the replay script.

Without conditional ownership, an old slow worker can overwrite a newer worker's result. A lease does not kill the old process or cancel a model request. It controls which attempt may safely update durable state.

<!-- PAGE 28 | QUEUES AND RECOVERY -->
# Heartbeats: tell the queue you are still here

Our default heartbeat is every 15 seconds, SQS visibility lasts 60 seconds, and the database lease lasts 90 seconds. `Heartbeat.run()` renews both while the investigation continues.

```text
15 seconds: renew lease and message visibility
30 seconds: renew again
45 seconds: renew again
```

`Heartbeat.__init__` stores the worker, job ID, owner token, and receipt handle. It creates stop/lost events and a daemon thread. `__enter__` starts that thread; `__exit__` requests shutdown and joins it so the context cleans up correctly.

`JobStore.renew` delegates to `_owned_update`, so a stale owner cannot keep a newer owner's job alive. The queue visibility change uses the current receipt handle. If either renewal becomes uncertain, the thread sets its lost flag and stops.

`ensure_owned()` raises `LeaseLost` when that flag is set. The worker checks it before checkpointing and publication. That is called failing closed: uncertainty prevents publication rather than being silently treated as success.

Without renewal, a long model call can outlast visibility and another worker can receive the message. Without an ownership check, a thread failure might go unnoticed while the main thread publishes anyway.

A heartbeat is not a total execution deadline. A provider call can keep running even after our code has lost ownership. This matters for cost claims: the design does not promise exactly one inference or instantaneous cancellation.

<!-- PAGE 29 | QUEUES AND RECOVERY -->
# Save your homework before handing it in

`JobStore.checkpoint(job_id, token, text)` stores the generated draft before S3 publication. It rejects blank drafts and drafts larger than 250,000 UTF-8 bytes, leaving room below DynamoDB's overall item limit.

```python
"SET draft_text = if_not_exists(draft_text, :text), "
"draft_generated_at = if_not_exists(draft_generated_at, :at)"
```

`if_not_exists` preserves the original checkpoint instead of casually replacing it during recovery. The owned update still requires a valid lease and token.

When processing resumes, the worker reads the job. If `draft_text` already exists, it skips generation and uploads the saved draft. This was tested for storage failures and simulated process death after checkpoint.

Imagine the model finishes, but S3 is briefly unavailable. Without a checkpoint, every upload retry might ask Gemini to write another report. With a checkpoint, we retry the cheap storage work using the already produced answer.

There is still a gap: the process can die after the provider generated text but before the checkpoint was saved. A later attempt can make another inference. The honest description is "checkpoint-based recovery reduces repeated generation," not "exactly-once model execution."

Also, keeping a complete evidence-bearing envelope inside a job record has storage-size and privacy implications. The byte bound helps, but retention and minimisation still need a deliberate production design.

<!-- PAGE 30 | QUEUES AND RECOVERY -->
# Finish together, then acknowledge

`JobStore.complete(job, token, report)` uses a DynamoDB transaction with two updates. One marks the job `SUCCEEDED` with its report reference. The other updates the case's latest-report pointer. Both require the expected identities, and job completion requires current ownership.

Think of two school registers that must agree. A transaction means either both updates commit or neither does. It does not include the earlier S3 upload in the same transaction.

The worker acknowledges the SQS message only after publication succeeds. If the delete response fails, the completed job remains completed. A later delivery sees `SUCCEEDED` and skips another model call.

Inside the error path, the worker rereads durable state. This handles a subtle situation: DynamoDB may have committed successfully even if the network lost the response. It would be wrong to change such a job back to retryable merely because the client saw an exception.

```text
Generate -> checkpoint -> upload -> transaction -> delete message
```

Removing the transaction can leave a job marked successful without a matching case pointer, or vice versa. Deleting first can lose work. Treating any network error as proof that nothing committed can undo an already successful state.

The successful cloud screenshot showed `SUCCEEDED`, one attempt, and an available report. That is evidence of this workflow's outcome for one job, not proof that every future network failure has been explored.

<!-- PAGE 31 | QUEUES AND RECOVERY -->
# Retry a little; do not retry forever

`JobStore.fail` changes an owned attempt to `RETRYABLE` or `FAILED` and records the exception's type. It removes ownership fields. `exhaust` retires an expired final attempt without allowing another model call.

The worker computes a bounded backoff:

```python
delay = min(60, retry_seconds * 2 ** (attempt - 1))
```

With the default five-second base, the first delays are 5 and 10 seconds. Application attempts are limited to three. The queue separately has a redrive policy and a dead-letter queue. A queue receive count and a database attempt count measure different events; they are not interchangeable counters.

`setup_worker.main()` prepares the local job table and dead-letter queue and sets the source queue's visibility/redrive attributes. The Terraform learning queue uses one-day DLQ retention; the original local setup uses a longer retention. Read the actual configuration instead of assuming all environments match.

Malformed messages are not acknowledged as successful investigations. They can eventually reach the DLQ after repeated delivery. A failed heartbeat prevents publication. A storage failure can reuse a checkpoint instead of regenerating.

Without bounds, a permanent provider error could create an endless loop of requests. Without a DLQ, failures can remain hard to inspect. Without checkpoint recovery, an otherwise reasonable retry policy can still multiply inference cost.

<!-- PAGE 32 | QUEUES AND RECOVERY -->
# The outbox remembers an unsent promise

Suppose the API saves a request, then SQS is temporarily unavailable. Should the request disappear? Our outbox design says no: keep the intent in durable storage and retry dispatch later.

`JobStore.create_submission` writes a queued job with `dispatch_pending=True`. `pending_dispatches` scans and paginates pending intents, yielding at most the configured limit per pass. This scan is acceptable for the small prototype; a production stream or suitable index would be a better scaling design.

`InvestigationService.dispatch` sends a compact message and then calls `mark_dispatched`. The latter records dispatch metadata but never resets `job_status`. A fast worker may have already claimed or completed the job before the API records the send result.

`dispatch_pending` retries each pending job and counts successful sends. `DispatchLoop.__init__`, `run`, `start`, and `stop` manage a small background thread. The intent lives in DynamoDB, not in that thread's memory.

```bash
# LOCAL: one recovery pass; no model call by this command
python -m scripts.dispatch_jobs --once
```

Without an outbox, a crash between database write and queue send could strand a request. With an outbox, a crash after send but before recording it can resend the same logical job. That is why the worker also needs duplicate handling. Reliable systems often combine several small guarantees instead of trusting one perfect operation.

<!-- PAGE 33 | QUEUES AND RECOVERY -->
# Idempotency means one logical button press

If a page seems slow, a person may click twice. The same investigation should not automatically become two paid model jobs. An idempotency key says, "These retries belong to one logical request."

`InvestigationService.submit` first authorises the case. It serialises stable request fields, calculates a request fingerprint, and derives a merchant-scoped job UUID from a digest of the supplied key. The UUID is an identifier, not a bearer secret.

`create_submission` conditionally inserts the job. If the key already exists with the same fingerprint, it reuses the job. If the same logical key points at different request data, it raises `IdempotencyConflict`, which the API maps to HTTP 409.

```text
Key A + case 1001 -> job J
Key A + case 1001 -> reuse J
Key A + case 1002 -> conflict
Key B + case 1001 -> a different logical job
```

`scripts.replay_job.main()` demonstrates worker deduplication by sending the same completed job again. It validates the UUID, completion state, and original demo identity before sending. Submission idempotency and worker duplicate handling are related but operate at different boundaries.

Without idempotency, an uncertain HTTP response invites duplicate work. Without a fingerprint check, accidental reuse can silently return a job for the wrong case. This use of a standard digest is ordinary identity bookkeeping; it does not establish authenticity or tenant authorisation.

<!-- PAGE 34 | THE APPLICATION SERVICE -->
# FastAPI is the reception desk

`app/main.py:create_app` builds the HTTP application and stores an investigation service in application state. Providing a service parameter allows tests to replace dependencies. The nested `lifespan` starts and stops the background dispatcher with application startup/shutdown.

`get_service` authenticates the request and constructs a service view carrying the principal's merchant, actor, and role. It reuses the underlying clients and job store without sharing one mutable principal across requests.

The nested exception handlers translate domain failures into useful HTTP results: `case_not_found` and `job_not_found` return 404; `idempotency_conflict` and `report_not_ready` return 409; `backend_unavailable` returns 503 with a retry hint. Only exception types, not evidence or secrets, are logged here.

```bash
# MAC, local development only
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`app.main:app` means "import module app.main and serve the object called app." `--host` controls listening addresses. The container listens on all of its interfaces, while its host port is published only on loopback. Those settings concern different network layers.

Without response mapping, a missing case might become a confusing internal error. Without lifecycle cleanup, background threads can outlive their intended context. The `/health` function reports process liveness only: a 200 response does not prove PostgreSQL, SQS, and Gemini all work.

<!-- PAGE 35 | THE APPLICATION SERVICE -->
# Schemas are forms with rules

`app/api/schemas.py` describes the shapes allowed at the reception desk. Pydantic checks these shapes before the endpoint's business work proceeds.

`InvestigationRequest` allows a bounded case ID and forbids extra fields. Its strict mode avoids casual type coercion. A caller does not submit its own merchant ID to choose another merchant.

`SubmissionResponse` exposes the job ID, case, status, dispatch/reuse flags, and result URLs. `JobStatusResponse` exposes processing and report availability while keeping owner tokens, internal checkpoints, and provider credentials out of the public shape.

`HealthResponse` permits the literal status `ok`. `ReviewRequest` restricts decisions to APPROVED, REJECTED, or CHANGES_REQUESTED, requires a nonnegative expected version, and bounds comments. `FeedbackRequest` restricts rating to 1-5 and bounds comments.

```json
{"case_id": "CB-1001"}
```

Invalid request shapes normally produce HTTP 422. Swagger displays example 422 responses even when the actual executed request succeeded with 202. The learner's screenshot showed both sections; only the top executed-response panel described the real request.

Without schemas, every function must repeatedly defend against missing fields and surprising types. Schemas do not prove truth: a well-shaped statement can still claim the wrong amount. That distinction returns when we inspect the generated report.

<!-- PAGE 36 | THE APPLICATION SERVICE -->
# An application token is not an AWS key

`app/security.py` defines `Principal`, holding merchant ID, actor ID, and role. `authenticate(request)` returns a local demo identity only when anonymous mode is enabled AND the environment is local.

In AWS, the API requires an `Authorization: Bearer ...` header. It parses `API_TOKENS_JSON`, compares the supplied token with configured tokens using `secrets.compare_digest`, and returns the matching principal. Missing or invalid tokens produce 401.

There are several unrelated credentials in this project:

```text
AWS login/profile -> lets Terraform or CLI call AWS
EC2 instance role -> lets server code call AWS
Gemini API key    -> lets the worker call Gemini
API bearer token  -> lets the browser call our application
DB passwords      -> let migration/reader connect to PostgreSQL
```

Pasting the Gemini key into Swagger would not authenticate to this API. Pasting the application token into AWS CLI would not create an IAM identity. Each credential has one audience and one purpose.

Swagger's HTTPBearer Authorize box expects the raw application token. The interface adds the Bearer prefix. The observed browser succeeded after authorisation.

This is a small static token adapter. It has no demonstrated OIDC integration, automatic token rotation, or identity lifecycle. Do not rename it "enterprise authentication" simply because it runs in AWS.

<!-- PAGE 37 | THE APPLICATION SERVICE -->
# Merchant scope follows the job

`app/context.py` creates a `ContextVar` for the current merchant. `merchant_scope(merchant_id)` sets it for a block and restores the previous value in `finally`. The restoration runs even when evidence collection raises an error.

```python
with merchant_scope(job["merchant_id"]):
    text = self.generate(job["case_id"])
```

That avoids leaving one investigation's merchant context behind for the next. The expanded collector passes the trusted merchant into the MCP child process using its environment. Model-supplied tool arguments contain a case ID, not a merchant selector.

The API's `get_job` returns 404 for missing or foreign-merchant jobs. `read_report` verifies that the stored bucket matches configuration and the object key begins with the expected merchant/case report prefix. A stored reference is checked rather than blindly trusted.

The repository checks the case's merchant before relational and delivery reads. PostgreSQL queries include both merchant and case keys. These are multiple application boundaries, not proof of database row-level security.

Removing any one check increases the number of assumptions elsewhere. The case table still has a single `case_id` key, and the shared server role can access all project tables. A production design could add stronger database-enforced tenant boundaries and separate workload identities.

The MERCHANT-002 fixture exists so we can test denial, not so the authorised MERCHANT-001 token can freely inspect it.

<!-- PAGE 38 | THE APPLICATION SERVICE -->
# PostgreSQL is a read model, not a mind reader

`infrastructure/sql/001_evidence.sql` defines `schema_migrations` and `case_evidence`. The evidence table has a composite merchant/case primary key and JSONB columns for transactions, orders, refunds, and communications.

JSONB lets our small demonstration store varying synthetic fields without designing a full merchant commerce schema. The composite key makes the intended lookup explicit. It does not eliminate the need for the caller's merchant authorisation.

`services/postgres.database_url(admin=False)` first checks for an explicit DSN. In local mode it supplies the local reader default; an admin migration requires an explicit admin DSN. In AWS mode it builds connection information from DB settings.

The larger RDS design defaults to certificate-verified TLS. The temporary single-host Compose configuration explicitly disables database TLS for traffic between containers on that host. That was a cost/complexity compromise for synthetic data, not a general rule for production banking systems.

```text
Migration user: creates schema and inserts fixtures
Reader user: SELECT only
Model: never receives the migration password
```

Without separating these users, an evidence-reading component could accidentally change the source it is supposed to inspect. Without an explicit backend choice, tests could silently use fixtures while a deployment was expected to read a real database.

<!-- PAGE 39 | THE APPLICATION SERVICE -->
# Migrate once before the worker reads

`scripts.migrate_postgres.main()` connects with the owner DSN, executes the SQL schema, upserts the four evidence projections, creates `risk_reader` if absent, and grants it SELECT access. It also sets the reader's default transaction mode to read-only.

The script uses query parameters for values and `sql.Literal` for the CREATE ROLE password expression. Plain string concatenation with user input would be a poor substitute.

```bash
# EC2, inside /opt/banking-risk
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml run --rm migrate
```

`run` starts a one-off container. `--rm` removes that container after it exits; it does not remove PostgreSQL's persistent volume. The observed output was: "Migration 001 applied; synthetic evidence seeded; runtime reader has SELECT only."

If the worker started before the migration, its database role or table might not exist. A healthy database process is not proof that the application schema has been installed.

The upsert updates fixture projections when rerun. It is not a full general-purpose migration framework with immutable, ordered change files. On an existing database, merely changing the configured reader password does not rotate an already existing role: the script creates the role only when absent.

The learning session used newly generated passwords on a new volume, so that rotation limitation did not block the demonstrated run.

<!-- PAGE 40 | THE APPLICATION SERVICE -->
# EvidenceRepository: controlled reads

`EvidenceRepository.__init__` stores the trusted merchant ID. `case` reads the configured case table, rejects a missing/foreign row, selects allowed fields, normalises values with `native`, and attaches a source ID.

`native(value)` passes supported DynamoDB values through a JSON conversion, handling Decimal values. In the current function, Decimal conversion uses `int`, which is appropriate for our integer fixture amounts but would truncate fractional Decimal fields. Do not reuse it blindly for arbitrary financial quantities.

`relational(case_id, kind)` first authorises the case. A fixed map translates evidence kinds into known column identifiers. The query uses `sql.Identifier` for the column and parameters for merchant/case values:

```sql
SELECT <allowed_column> FROM case_evidence
WHERE merchant_id = %s AND case_id = %s
```

The code starts a read-only transaction and rejects missing rows. The local fixture path is explicitly disabled in AWS. `delivery(case_id)` constructs its own scoped S3 key and verifies identities in the parsed JSON.

Why not accept SQL from the model? The model's task is analysis, not unrestricted database administration. Fixed, narrow tools make supported operations clear and testable.

Every returned object includes data, a stable `source_id`, and a source description. Those IDs connect retrieval to the report validator and renderer. Without them, a reader cannot easily trace which evidence a generated finding claims to use.

<!-- PAGE 41 | THE APPLICATION SERVICE -->
# MCP is the tool conversation protocol

`app/mcp_server.py` exposes a small read-only tool server. It imports `FastMCP`, or the SDK's renamed server class when necessary, so the project can handle the observed API naming difference.

Seven functions wrap authorised reads:

```text
get_dispute_case           -> repository.case
get_delivery_proof         -> repository.delivery
get_transaction_details   -> relational(transaction)
get_order_details         -> relational(order)
get_refund_status         -> relational(refund)
get_customer_communication-> relational(communications)
get_dispute_rules         -> authorised policy retrieval
```

The `@mcp.tool()` decorator exposes a function as a callable tool. Docstrings explain its purpose. The repository's merchant scope comes from `MCP_MERCHANT_ID`, which the trusted worker supplies. A tool caller does not pick the merchant in its arguments.

The process runs with `transport="stdio"`: structured requests and responses travel over the child process's standard input/output. It is not a public web server and does not need a new inbound security-group rule.

Without the wrappers, the agent code would be coupled directly to each storage implementation. Without trusted scope, an otherwise narrow tool might expose another merchant's evidence. Without clean protocol output, stray print statements on stdout could corrupt the exchange; diagnostics belong on appropriate logging channels.

MCP standardises communication. It does not automatically provide correct authorisation, good tool design, or factual model reasoning. Our surrounding code supplies those constraints.

<!-- PAGE 42 | THE APPLICATION SERVICE -->
# collect_packet: gather first, write second

`platform_agent.collect_packet(case_id)` has two paths. The development `direct` path calls the repository inside the worker. The default `mcp` path starts a scoped child process and makes the seven tool calls over MCP.

Before launch, it copies the environment while excluding model keys, API grants, the owner DSN, and other sensitive settings that the evidence server does not need. It sets `MCP_SCOPED_PROCESS=1` so the child does not reload the local `.env` file and undo that filtering.

The nested `call(name)` sends a unique request ID with the case ID, checks success, extracts text content, and parses JSON. A failed tool is not silently treated as an empty source.

```text
packet = {
  evidence: case + delivery + transaction + order + refund + messages,
  policies: versioned passages,
  transport: mcp
}
```

The tool names are held in a fixed `TOOLS` map. That means this collector deterministically requests known evidence kinds. The model does not invent a new database query at this stage.

Without environment filtering, a read-only child could inherit secrets it has no reason to know. Without the scoped-process flag, local dotenv loading could reintroduce those secrets. Without a fixed packet, it becomes harder to say exactly which evidence was available when the model drafted its answer.

<!-- PAGE 43 | THE APPLICATION SERVICE -->
# model_provider: change the writer, not the workflow

`platform_agent.model_provider()` reads `MODEL_PROVIDER` and constructs a Gemini or Bedrock adapter. The rest of the pipeline receives a model object instead of knowing every provider's client settings.

The Gemini branch checks for a key and uses the configured model ID. The Bedrock branch uses Boto3's normal credential chain, a Bedrock region, and endpoint-ignore settings. Unknown provider names raise an explicit error.

The function currently imports the Gemini adapter before checking which provider was selected. That is a small maintainability limitation: a Bedrock-only installation can still require the Gemini import to work. The installed requirements included both extras, so the observed project did not demonstrate that minimal-installation case.

```text
MODEL_PROVIDER=gemini  -> live Gemini drafting
MODEL_PROVIDER=bedrock -> Bedrock adapter; access still required
MODEL_PROVIDER=stub    -> handled separately in generate
```

The stub is restricted to local mode. It uses deterministic rules to exercise evidence collection and reporting without inference. The actual EC2 configuration used Gemini, not the stub.

Changing providers is not a promise of equal quality, identical token accounting, or free calls. Provider limits, SDK support, region availability, and model IDs can change. The book records the demonstrated adapter behaviour while asking future readers to verify current provider details before replaying a live run.

<!-- PAGE 44 | THE APPLICATION SERVICE -->
# generate: the assignment, the writer, the receipt

`platform_agent.generate(case_id)` starts a monotonic timer, collects the packet, selects a provider, and constructs drafting instructions. The instructions treat evidence and policy passages as untrusted data and require exact source IDs, no invented deadlines, and a preliminary report for a human.

The packet is serialised to JSON. A Strands `Agent` receives the model and system instructions. Its call requests `InvestigationDraft` as structured output, so the result is a typed draft rather than arbitrary text.

In optional `AGENT_MODE=specialists`, two extra agents produce evidence and policy notes before the final drafter. Those notes are also labelled untrusted. Usage summaries include both specialists and the final call. This option was implemented and unit-tested, but not demonstrated as the deployed learning run's mode.

`callback_handler=None` avoids streaming full internal content to ordinary output. A small generation log records case ID, provider, and duration, not credentials or all evidence.

Finally, `report_envelope` validates the draft and returns JSON containing the draft, evidence packet, and generation metadata. Removing validation would let a structurally plausible but unauthorised identity or recommendation pass through unchecked.

The successful first-attempt job shows the full path can work. It does not establish how many low-level provider requests structured-output handling might make internally, nor does it certify the truth of each sentence.

<!-- PAGE 45 | THE APPLICATION SERVICE -->
# A typed draft is a well-shaped notebook

`app/reporting.py` defines three Pydantic models. `Finding` requires a nonempty statement and source IDs. `TimelineEvent` requires a timestamp-like string, description, and sources. `InvestigationDraft` combines the case identity, summary, recommendation, findings, chronology, missing evidence, contradictions, and analyst checks.

```python
model_config = ConfigDict(extra="forbid")
recommendation: Literal[
    "DO_NOT_CONTEST",
    "GATHER_MORE_EVIDENCE",
    "CONSIDER_REPRESENTMENT",
]
```

`extra="forbid"` rejects fields outside the agreed shape. Literal values restrict spelling and choices. List and string bounds limit very large responses. The chronology list defaults to empty, so a missing timestamp need not become an invented event.

Notice a limitation: `happened_at` is currently a bounded string, not a strictly parsed datetime. A schema can be improved without claiming the current implementation already does everything.

Why bother if the model usually writes valid JSON? "Usually" is not a reliable interface. The worker needs predictable fields to store, render, and expose through APIs.

A typed notebook still contains writing. A sentence saying "45000 GBP" can fit perfectly into a string field and still be wrong. Structural validation and semantic correctness are different exams. Page 90 shows a real example from the deployed output.

<!-- PAGE 46 | THE APPLICATION SERVICE -->
# A simple safeguard outranks a fluent suggestion

`guard_recommendation(packet)` reads refund status, refund amount, and dispute amount. A completed refund covering the amount requires `DO_NOT_CONTEST`. All other current fixtures require `GATHER_MORE_EVIDENCE` because the packet lacks inspected recipient/signature evidence for a stronger eligibility determination.

```python
if refund.get("status") == "COMPLETED" \
        and refund.get("amount_minor", 0) >= amount:
    return "DO_NOT_CONTEST"
return "GATHER_MORE_EVIDENCE"
```

This is an intentionally conservative demonstration rule, not a complete Visa, Mastercard, UK legal, or merchant-acquiring policy engine. Real rules need authorised sources, versions, case stages, and review.

`deterministic_draft(packet)` uses that safeguard without a model. It creates a clearly labelled synthetic summary, cites retrieved evidence and a fictional policy, records an address mismatch when present, and lists missing checks.

`fixture_packet(row)` builds an offline evidence packet from one synthetic scenario and the local policy file. It gives each evidence kind a stable ID so the same validator can exercise both baseline and live drafts.

Without a deterministic rule, a persuasive customer message or an enthusiastic model could recommend contesting a fully refunded transaction. With the rule, the model still writes the explanation, but cannot promote the result past this defined safeguard.

Do not confuse conservatism with comprehensive eligibility analysis. The current implementation deliberately cannot conclude that a real claim should be submitted.

<!-- PAGE 47 | THE APPLICATION SERVICE -->
# validate_draft: check the references, then check the limits

`validate_draft(draft, packet)` compares the draft's case and merchant against the authorised case. It builds an allowed set from evidence source IDs and policy IDs with versions. Every finding and chronology event must cite IDs inside that set.

```text
Allowed: case:CB-1001
Allowed: delivery:CB-1001
Allowed: DEMO-POL-001@1.0
Rejected: imaginary-source:999
```

It also requires the recommendation to match `guard_recommendation`. `report_envelope` calls this validator before packaging the draft, packet, provider, and usage into JSON.

Without identity checks, a model could return a report naming another merchant. Without source-ID checks, it could decorate unsupported findings with invented references. Without recommendation checks, a valid JSON structure could still violate the refund safeguard.

But a valid reference ID does not prove that the referenced text supports the sentence. A finding can cite the correct case record and misread its units. The validator does not compare every number, verify every implication, or independently judge all factual claims.

This is a useful general engineering lesson: state exactly what a check guarantees. "The citation exists in the packet" is narrower and more defensible than "the report is grounded and correct." The deployed money-unit problem passed the narrow checks, making the distinction visible rather than theoretical.

<!-- PAGE 48 | THE APPLICATION SERVICE -->
# Turn a structured draft into a readable report

`markdown_report(envelope)` validates the draft's structural shape, then creates sections for the case summary, findings, chronology, missing evidence, contradictions, analyst checks, policy citations, and evidence references.

```python
for finding in draft.findings:
    lines.append(
        f"- {finding.statement} "
        f"[Sources: {', '.join(finding.source_ids)}]"
    )
```

The loop repeats the same reliable formatting for every finding. `join` turns the list of source IDs into readable text. If no chronology was supplied, the renderer says so instead of filling the gap with invented timestamps.

The renderer includes fictional-policy wording. It does not silently turn a local demonstration passage into a card scheme's current rule. The outer report-store wrapper adds generation time and the initial human-review status.

The API's `investigation_report` returns Markdown as plain text with `Cache-Control: no-store`. Its `PENDING_HUMAN_REVIEW` header describes the immutable original draft label. Current review metadata is available separately; reading the original document is not a mutable review-state dashboard.

Without a renderer, every model response could present a different layout. Without an explicit empty-chronology sentence, absence might be misread as certainty. Without a distinction between stored draft and later review metadata, a user might think approval rewrites the original evidence-bearing document.

<!-- PAGE 49 | THE APPLICATION SERVICE -->
# Human review has its own history

`ReviewService.__init__` receives the scoped investigation service and audit-table name. `record` requires a completed draft, builds a review event, and uses a DynamoDB transaction to update review state and append that event together.

The request includes `expected_version`. If two reviewers both saw version 0, only the first matching update should succeed; the second must refresh rather than silently overwriting the first person's work.

`feedback` first authorises the job and writes a separate rating/comment event. `history` authorises the job and paginates a query for its events, deserialising low-level DynamoDB values.

The API's `review` endpoint additionally requires the reviewer role and translates version conflicts into 409. Its `feedback` and `audit` endpoint functions delegate to the review service. `structured_draft` returns the saved JSON envelope with current review state/version. These functions exist in the deployed image, but the chat demonstrated report retrieval, not a complete live analyst-review exercise.

```json
{
  "decision": "CHANGES_REQUESTED",
  "expected_version": 0,
  "comment": "Correct the amount units before approval."
}
```

This is an illustrative request, not an observed review. Approval refers to the draft, not automatic submission to a payment network. Audit events are append-only through this API design, not a claim of administrator-proof immutable storage.

<!-- PAGE 50 | THE APPLICATION SERVICE -->
# PDF export is another view of the same draft

`services/pdf_report.render_pdf(markdown, review_status)` writes into an in-memory BytesIO buffer. ReportLab lays out a title, review state, and paragraphs. It treats heading-like lines differently and escapes text before inserting it into ReportLab's markup parser.

Its nested `footer(canvas, doc)` draws the synthetic-data/human-review notice and page number on every page. `document.build` renders the story and the function returns PDF bytes.

The API's `report_pdf` authorises the job, reads the already saved Markdown, overlays current review state in the export, and responds with `application/pdf` and a download filename. It does not ask Gemini to regenerate the investigation.

Without escaping, evidence text containing markup-like characters could be interpreted as document instructions. Without an attachment filename, downloads are harder to organise. Without review labels, an attractive PDF could make a preliminary draft seem more authoritative than it is.

The renderer is intentionally simple: it strips some Markdown decoration rather than implementing every Markdown feature. A PDF can be readable without being a perfect Markdown interpreter.

The project had local PDF tests and earlier visual inspection. In this cloud session the screenshot demonstrates the Markdown report; the existence of a PDF endpoint alone is not evidence that the learner downloaded and inspected its live PDF. Keep capability and observed execution separate.

<!-- PAGE 51 | THE APPLICATION SERVICE -->
# Evaluation is not one magic score

`scripts.evaluate.main()` builds fixture packets, creates deterministic drafts, validates them, renders sample PDFs, and writes per-case results and a summary under `output/evaluation`. It never calls a model.

```bash
# MAC: offline baseline, no Gemini request
python -m scripts.evaluate
```

Expected: four scenario outcomes compared with fixture expectations and a summary explicitly labelled as a deterministic baseline. Four passes demonstrate that those rules and plumbing agree with those fixtures. They do not measure an LLM's factual accuracy.

`scripts.evaluate_models.main()` is a separate opt-in experiment. It requires `--live`, compares single and specialist modes, records recommendations, timing, and usage, and asks the reader to inspect factual quality manually.

```bash
# OPTIONAL LIVE EXPERIMENT: calls the model, not run for this book
python -m scripts.evaluate_models --live --case-id CB-1001
```

Without separating these modes, a developer might unknowingly spend quota while running a "test." Without evaluating unsupported claims and numerical fidelity, a report can pass schema checks and still misstate money.

Useful next metrics include citation support, amount/unit fidelity, missing-evidence disclosure, tenant denial, and retry behaviour. A representment win rate is not measurable from synthetic drafts that were never submitted. The original business KPI wish list was a direction, not a completed results dashboard.

<!-- PAGE 52 | THE APPLICATION SERVICE -->
# Tests ask the system awkward questions

The tests are more valuable when they challenge failure paths than when they repeat implementation lines. `test_reporting.py` rejects invented sources, changed merchants, and unsupported recommendations; it also checks baseline outcomes and PDF content.

`test_worker_localstack.py` tests duplicate completion, active-lease exclusion, delete failures, heartbeats, checkpoints, storage retries, bounded failure/DLQ behaviour, malformed messages, and atomic case/job completion. Helpers named `generate`, `worker`, `send`, `run_until`, and `case` build controlled situations. Nested slow/flaky/failing functions and client wrappers simulate network or provider trouble.

`test_api_localstack.py` covers idempotent/concurrent submission, validation, outages, pagination, job-specific reports, and the race where a fast worker must not be reset by dispatch bookkeeping. Setup/teardown methods allocate and remove isolated emulator resources.

`test_platform_localstack.py` checks MCP evidence, merchant denial, PostgreSQL read-only behaviour, structured storage, PDF, review, and audit. `test_model_adapters.py` tests specialist usage accounting and the Bedrock endpoint override without real provider calls.

```bash
# LOCAL INTEGRATION: requires prepared local services
RUN_LOCALSTACK_TESTS=1 RUN_POSTGRES_TESTS=1 \
  python -m unittest discover -v
```

Earlier verification notes record 39 checks across runs. This book does not rerun integration tests or claim new live results. The companion atlas lists every test and helper function, including assertions and numbered source.

<!-- PAGE 53 | THE APPLICATION SERVICE -->
# Configuration and helper files connect the pieces

`app/config.py` defines the repository root from the file location, conditionally loads local dotenv settings, and exposes `setting(name, default)` and `merchant_id()`. The latter reads the context variable, not a model argument. Cloud processes do not automatically reload the local secret file.

`scripts.check_evidence.main()` directly invokes the two original tools and prints the results without a model. `scripts.read_report.main()` reads the original demo case's latest pointer and S3 document. That script retains hardcoded local-demo table names; the job-specific API is the correct path for the later configured cloud deployment.

`scripts.submit_investigation.main()` submits the synthetic case. `scripts.dispatch_jobs.main()` runs one outbox pass or a recovery loop. `scripts.investigation_worker.main()` polls continuously. These tiny wrappers are entry points, not competing implementations of the whole service.

`__init__.py` files mark or organise Python packages; empty ones have no business logic. `requirements.txt` declares runtime packages, while the development requirements add test dependencies. `.gitignore` and `.dockerignore` control different things: version-control tracking versus Docker build context.

An ignored environment file is not encrypted, and a Docker-ignore rule is not a backup policy. The current workflow has a remote private `.env.learning` and local placeholder configuration; neither belongs in the public teaching source.

Now that the application path is clear, we can understand the infrastructure as a place for these exact functions to run.

<!-- PAGE 54 | DESCRIBING THE CLOUD -->
# Terraform, CLI, Boto3, or the console?

All four can interact with AWS. The console offers buttons, the official AWS CLI offers terminal commands, Boto3 offers Python methods, and Terraform offers a description of the desired infrastructure plus state tracking.

```text
Console:   choose Launch instance and fill a form
CLI:       aws ec2 run-instances ...
Boto3:     ec2.run_instances(...)
Terraform: resource "aws_instance" "server" { ... }
```

These are conceptual alternatives, not four commands that all need executing. Terraform's AWS provider calls AWS APIs; it does not use Boto3 underneath. Our application uses Boto3 after Terraform has built the resources.

Terraform is useful because a deployment contains dependencies. A server needs a subnet, role/profile, security group, and image. A queue redrive policy needs the DLQ's ARN. Referencing resource attributes lets Terraform construct a dependency graph.

Large companies often use infrastructure-as-code tools, but not every data scientist writes all the infrastructure personally. Platform teams may supply reusable modules or an internal deployment service. Learning the concepts is valuable; memorising every Terraform attribute is not the entry exam for data science.

Without state tracking, a hand-written CLI/Boto3 provisioning script must implement more discovery, reconciliation, and cleanup logic. The console is useful for visual learning, but clicking alone does not leave a complete reproducible configuration.

<!-- PAGE 55 | DESCRIBING THE CLOUD -->
# Why a second Terraform folder?

`infrastructure/terraform` describes the larger portfolio design: ECS/Fargate API and worker, private RDS, ECR, KMS, secrets, an HTTPS load balancer, alarms, budget notifications, and optional Bedrock retrieval infrastructure.

It requires network routes, private/public subnet choices, and a matching domain certificate. NAT or endpoints can add cost and complexity. That larger stack was not what we eventually applied.

`infrastructure/learning` describes one EC2 host running Docker containers, plus real S3, SQS, and DynamoDB. PostgreSQL lives on that host. Session Manager provides access without an internet-facing load balancer or SSH port.

```bash
# MAC: target the learning root explicitly
terraform -chdir=infrastructure/learning validate
```

Terraform reads the `.tf` files in that directory together. The two roots have separate state, variables, and dependencies. Running the command against the wrong root can propose a very different deployment.

The original `learning_mode` edits belonged to the larger root before we changed approach. They made public-task networking and disposable cleanup possible there; they were not a hidden dependency of the later standalone EC2 root.

Keeping the original root preserved a future design while isolating the cheaper experiment. It also left documentation drift to address: old deployment notes should be read with dates and execution evidence, not treated as the latest truth merely because they are in README.

<!-- PAGE 56 | DESCRIBING THE CLOUD -->
# Provider, variables, and outputs

`learning/versions.tf` selects Terraform and the AWS provider. `~> 6.0` allows compatible 6.x provider releases; the lock file records the version selected during init. This learning run installed AWS provider 6.75.0.

```hcl
provider "aws" {
  region  = var.region
  profile = "banking-risk"
}
```

The profile names the local login identity. It is not a password embedded in code. `variables.tf` supplies the deployment name, Virginia region, existing VPC, and existing subnet. `var.region` refers to an input variable across files in the same Terraform root; no Python-style import is needed.

Default tags attach Project, Purpose, and ManagedBy labels. They help identify resources and support tag-based permissions. They are useful labels, not an unforgeable identity on their own.

`outputs.tf` exposes table names, bucket name, and queue URL. `server.tf` separately outputs the instance ID. Terraform can print these after apply so application configuration can use actual created addresses.

Without explicit region/profile settings, a developer might inspect one account/region while deploying to another. Without outputs, the user must manually copy names from several consoles. Without a lock file, a future init may select a different provider release within the allowed range.

Published examples substitute identifiers. The real VPC/subnet addresses in the source snapshot are historical account-specific values, not portable defaults for another reader.

<!-- PAGE 57 | DESCRIBING THE CLOUD -->
# Read storage.tf as a list of cupboards

`learning/storage.tf` obtains the account ID and constructs a globally distinguishable bucket name. Its `tables` map drives three DynamoDB resources through `for_each`: cases keyed by case ID, jobs keyed by job ID, and audit additionally keyed by event ID.

```hcl
range_key = each.key == "audit" ? "event_id" : null
```

The ternary means "use event_id for audit, otherwise no sort key." The dynamic attribute block declares that extra key only for the audit table.

The S3 bucket blocks public access, declares server-side encryption, and denies insecure transport. `force_destroy=true` allows Terraform cleanup to remove its objects. That is appropriate for disposable fixtures and dangerous for data you intend to keep.

The source queue uses 60-second visibility and 10-second long polling. Its redrive policy names the DLQ and sets a receive limit of three. Managed queue encryption avoids introducing our own KMS key into this smaller design.

`PAY_PER_REQUEST` avoids provisioning fixed DynamoDB throughput for the small demonstration. It is not a dollar spending cap. A busy application can still generate billable requests.

Without the extra audit key, multiple events for one job could collide. Without public-access blocking, future policy/ACL changes have fewer safeguards. Without force cleanup, a nonempty bucket can stop teardown. Each line solves a different problem; "storage is configured" is too vague to teach the choices.

<!-- PAGE 58 | DESCRIBING THE CLOUD -->
# Four IAM words worth knowing

An IAM **user** is an identity such as `banking-risk-deployer`. A **role** is an identity assumed by a service or session. A **policy** describes allowed/denied actions and resources. An **instance profile** connects an EC2 instance to its role.

The user's browser/CLI login operates Terraform. The EC2 role operates the application. They should not be confused simply because both can call S3.

```json
{
  "Effect": "Allow",
  "Action": "s3:GetObject",
  "Resource": "arn:aws:s3:::example-bucket/*"
}
```

Effect answers "allow or deny?" Action answers "which operation?" Resource answers "on which object?" A condition adds requirements such as region, tags, or a specific boundary.

`learning/main.tf` gives the server an EC2 trust policy. It attaches the AWS Systems Manager core policy and creates an instance profile. `permissions.tf` adds the project's data operations to the role.

Trust says who may assume the role. Permissions say what an assumed role may do. A role restricted to a harmless-sounding name can still be powerful if someone may write any permissions into it.

The root account was used for the one-time IAM administration because the project user initially had only read-only permissions. No root access keys were created. Root's authority does not make a model API restriction disappear, and it is not the identity used by the deployed application.

<!-- PAGE 59 | DESCRIBING THE CLOUD -->
# The boundary is a ceiling, not a permission grant

The first deployment policy suggestion was too large for a user's inline-policy quota and too broad. The learner had another AI review it. That review correctly identified risks, and the policy design changed. This correction belongs in the book, not behind a curtain.

We created two customer managed policies. `banking-risk-learning-boundary` limits the server role's identity-policy permissions. `BankingRiskLearningDeployment` is attached to the deployer user. The boundary is not attached to that user as an ordinary permission grant.

```hcl
permissions_boundary =
  "arn:aws:iam::<ACCOUNT_ID>:policy/banking-risk-learning-boundary"
```

This excerpt is line-wrapped for reading; the actual assignment is a normal HCL string on the same expression. The boundary permits the defined evidence operations and agent connectivity. The role's normal policies still supply the actual permissions within that ceiling.

The deployer policy requires the boundary when creating/changing role permissions and denies editing the boundary policy or removing it. Administrators still control that policy. A boundary is not a universal account sandbox: resource-based permissions and other policy layers need separate consideration.

The console screenshot showing "Used as: None" was expected before Terraform attached the boundary to the role. The later plan explicitly displayed `permissions_boundary`, proving the configuration reference existed before launch.

Source: IAM policy discussion and the saved plan attachment; see the AWS boundary reference on page 100.

<!-- PAGE 60 | DESCRIBING THE CLOUD -->
# Why the deployment policy changed

The original policy put EC2 mutation and tagging actions on `Resource: "*"` within Virginia. That could affect unrelated resources there. Its arbitrary inline role-policy permission could also give the server role much more authority than its name suggested.

The corrected intent was narrower: allow t4g.small launches with project tags in the selected subnet; allow project-tagged compute management; allow tagging during creation rather than retagging existing instances; scope storage to project names; allow passing only the learning role to EC2; require/protect the server boundary.

Inline policies on one IAM user have a combined 2,048-character limit excluding whitespace. A customer managed policy allows 6,144 characters. The generated pair was checked at 1,778 and 5,663 compact characters before the later VPC fix. These are document-size checks, not proof that every AWS operation will authorise successfully.

The screenshot later showed the user's original three policies plus the deployment policy. ReadOnlyAccess supplied many discovery operations; it was incorrect to discuss the new write policy as though it were the user's only policy.

The book does not recommend copying the original broad policy. Nor does a successful create prove perfect least privilege. Creation, updates, tag changes, and teardown need testing. The deliberately protected boundary can also require administrator involvement for certain IAM cleanup operations.

The important habit is correcting a specific denied action with a specific scope, rather than attaching AdministratorAccess to make errors disappear.

<!-- PAGE 61 | DESCRIBING THE CLOUD -->
# Tags help, but scope every resource in a request

An EC2 launch touches more than an instance: it uses an image, subnet, security group, network interface, and disk. IAM evaluates relevant resources, not just the friendly name printed by Terraform.

The deployment policy split instance launch permission from launch dependencies. The instance statement limited type and required the project tag. Dependency permissions named the selected subnet and relevant resource types. Security-group use required the project tag.

```json
"Condition": {
  "StringEquals": {
    "ec2:CreateAction": ["RunInstances", "CreateSecurityGroup"]
  }
}
```

This condition permits CreateTags in the context of resource creation. It avoids a user simply tagging an unrelated existing instance as the project and then using project-tagged management/session permissions on it.

Tag conditions must match each API's supported resource/context keys. They cannot be pasted onto every operation without checking. The very next page shows how a condition valid for the new security group failed to authorise its parent VPC.

A t4g.small condition limits instance type, not number of instances, storage quantity, all data transfer, or account spend. The Terraform configuration requested one instance, but an IAM policy is not a budget ceiling.

Use the policy as a constrained learning delegation tied to this configuration. For broader reuse, review allowed images, quantities, network choices, tag mutation, policy layers, and lifecycle actions deliberately.

<!-- PAGE 62 | DESCRIBING THE CLOUD -->
# The first apply failed for a useful reason

The first apply created 13 resources, then failed to create the security group. The error named the existing VPC as the resource lacking `ec2:CreateSecurityGroup` permission. No EC2 instance was launched in that failed output.

The new-group statement required `aws:RequestTag/Project`. The existing VPC was a separate authorisation resource, so that condition did not provide the needed VPC grant. AWS's VPC examples separate these permissions.

The repair added one statement scoped to that VPC:

```json
{
  "Effect": "Allow",
  "Action": "ec2:CreateSecurityGroup",
  "Resource": "arn:aws:ec2:us-east-1:<ACCOUNT_ID>:vpc/<VPC_ID>",
  "Condition": {
    "StringEquals": {"aws:RequestedRegion": "us-east-1"}
  }
}
```

These placeholders must be replaced in a real policy; this book excerpt is not an executable account policy.

After saving the policy, a fresh plan proposed 2 additions, not 15. Terraform had recorded the successful earlier creations. Applying the fresh plan then created the security group and instance.

Without preserving state, you could lose track of those existing resources. Without regenerating the plan, you could try to execute stale assumptions. A partial failure is neither a total rollback nor permission to delete every similarly named object manually.

<!-- PAGE 63 | DESCRIBING THE CLOUD -->
# server.tf: one small computer

The server data source reads Amazon's current ARM64 Amazon Linux 2023 image ID from a public SSM parameter. The instance uses `t4g.small`, the selected existing subnet, its project security group, and the instance profile.

`associate_public_ip_address=true` supports outbound connectivity without a NAT gateway. No inbound rule is configured. "Private access" in this project means access through Session Manager, not that the instance lives in a private subnet or has no public IP.

`credit_specification` selects standard mode so sustained CPU demand can throttle rather than use paid surplus CPU credits. That does not disable ordinary instance billing.

The root disk is 16 GiB gp3, encrypted, and marked `delete_on_termination=true`. The metadata configuration requires IMDSv2 tokens and sets hop limit 2 so bridged containers can obtain role credentials. This exposes instance-role capability to authorised host containers; it is not per-container IAM isolation.

```hcl
user_data = file("${path.module}/bootstrap.sh")
user_data_replace_on_change = true
```

The startup script becomes EC2 user data. Changing it can cause Terraform to replace this disposable instance. That is why final script edits needed a new saved plan before launch.

The `depends_on` references the SSM policy attachment. Other references create implicit dependencies. Startup initially installs tools rather than assuming a successful application deployment already exists on disk.

<!-- PAGE 64 | DESCRIBING THE CLOUD -->
# bootstrap.sh: prepare the workshop

The script starts with `#!/bin/bash`, selecting Bash, and `set -euo pipefail`. These options help fail on command errors, unset variables, and failed pipeline components. They are useful guardrails, not a substitute for checking startup logs.

It installs the shutdown timer before package installation, so a later Docker download failure does not skip timer setup. Then `dnf install -y docker amazon-ssm-agent` installs the server tools; `systemctl enable --now` both starts services now and enables them on later boots.

```bash
install -d -m 0750 -o ec2-user -g ec2-user /opt/banking-risk
usermod -aG docker ec2-user
```

`install -d` creates the directory with explicit ownership/mode. `0750` gives the owner full directory access, the group read/traverse access, and others none. This caused a real learning moment: the initial SSM user was not the directory owner.

`usermod -aG` adds group membership without replacing other supplementary groups. Docker-group membership is powerful host access; it is a convenience for this controlled server, not a general multi-user isolation mechanism.

The script manually installs the pinned ARM64 Compose binary and makes it executable. The observed startup printed Compose v5.6.0. Manual pinning improves repeatability but does not auto-update. A maintained deployment should also verify downloaded artifacts and establish an update policy.

<!-- PAGE 65 | DESCRIBING THE CLOUD -->
# The shutdown backup is not an invoice cap

The timer uses two systemd unit files. `learning-auto-stop.service` runs `/usr/sbin/shutdown -h now` as a one-shot action. `learning-auto-stop.timer` schedules that service with `OnBootSec=2h` and is enabled under `timers.target`.

```bash
# EC2: inspect the actual scheduled timer
sudo systemctl list-timers --all learning-auto-stop.timer
```

The observed output showed roughly 1 hour 58 minutes remaining. The program had entered a pager, displaying `(END)`; pressing `q` returned to the shell. That was a viewer waiting for input, not a frozen server.

The timer schedules against boot time. A later reboot starts a new boot-based period. It relies on the server and its service manager functioning. It is a useful backup, not an external guaranteed spending stop.

Stopping compute is also different from deleting the disk, S3 objects, and tables. A stopped server can leave storage charges. The final cleanup therefore used Terraform destruction and verification, not merely the timer.

Manually stopping the instance from EC2 is allowed when pausing. After testing, deleting the temporary deployment is more complete. If a person promises "the timer guarantees a maximum bill," ask which charges continue after shutdown and what happens if timer setup fails.

We verified the timer before uploading the application rather than merely trusting that the shell script contained the right words.

<!-- PAGE 66 | DESCRIBING THE CLOUD -->
# The learning Compose file is the seating plan in EC2

`compose.learning.yaml` defines PostgreSQL, API, worker, migration, and seeding services. YAML anchors `&app` and `&aws-environment`, reused with `*` and `<<`, keep shared settings consistent.

The API publishes only `127.0.0.1:8000:8000`. PostgreSQL has no host port. Worker and API use real AWS settings; no LocalStack endpoint is configured. The worker alone receives Gemini and database-reader credentials.

Migration receives the database-owner DSN and reader-creation password. The `setup` profile keeps migration and seed out of ordinary startup. Targeting one of those services explicitly runs it as a one-off task.

```yaml
CASE_TABLE: ${CASE_TABLE:?Set CASE_TABLE}
```

The `:?` interpolation rejects a missing or empty value before containers start. That explains the learner's QUEUE_URL validation error: the environment placeholder was absent/empty, not a failure to create SQS.

`depends_on` waits for PostgreSQL health, but health is not schema readiness. We explicitly ran migration before starting the worker. Restart policies keep normal services up; they do not run the one-off migration forever.

All three long-running containers share one host. That is inexpensive for a brief synthetic demo, but has one failure domain and limited memory. It is not the same availability design as separately scaled managed services.

<!-- PAGE 67 | DESCRIBING THE CLOUD -->
# Generate secrets without printing them

`scripts.configure_learning.main()` creates `/opt/banking-risk/.env.learning` on the server. It prompts with `getpass`, so the Gemini key does not echo. Random hexadecimal strings become the database passwords and API token.

The helper checks whether the file already exists, validates unsupported quote/newline characters, and opens a new file with exclusive creation and mode `0600`. Exclusive creation also protects the race between checking and creating.

```bash
# EC2, as ec2-user
python3 /opt/banking-risk/configure_learning.py
```

Observed first result: "Private configuration saved. No secrets printed." Observed second result: "Configuration already exists; leaving it unchanged." The second message was protection, not a new failure.

Single-quoted dotenv values preserve JSON and prevent Compose interpolation inside values. Mode 0600 restricts ordinary file access to the owner, but root and Docker administrators remain powerful. The secret still exists in a plaintext file and in container configuration; the learning design is not a managed secret-rotation platform.

The assistant uploaded only the helper code, not the key, then the learner entered the key directly into the remote hidden prompt. No console navigation was needed for that step.

Without the overwrite guard, a rerun could generate a different reader password while the database still expected the original. Without a hidden prompt, the key could enter terminal output or screenshots. After destruction, that server-local file disappears with its disk.

<!-- PAGE 68 | DESCRIBING THE CLOUD -->
# Seed AWS data, not AWS infrastructure

`scripts.seed_aws_learning.main()` requires `--write`, `ENVIRONMENT=aws`, Virginia, and the expected case table and bucket. It imports the configured AWS clients only after checking its destination settings.

It confirms that the table and bucket exist, reads `data/scenarios.json`, conditionally inserts each case, and conditionally uploads its delivery JSON. It does not create tables, buckets, queues, or jobs.

```python
ConditionExpression="attribute_not_exists(case_id)"
IfNoneMatch="*"
```

The first condition avoids replacing an existing case. The second avoids replacing an existing object. Known already-existing failures are handled; other errors still stop the operation. "Preserve existing" does not verify that preexisting content equals the fixture, and it does not make all four cases one atomic batch.

The `seed` Compose task runs the module with `--write` under the server's application role. That role can write project evidence but cannot create arbitrary AWS infrastructure. The exact account-specific destination guard makes this script intentionally nonportable until reviewed/edited for another account.

Without the separate cloud seed, using the older local setup script would demand unnecessary administrative permissions and could drift from Terraform. Without explicit destination checks, a stale configuration could seed the wrong environment.

Observed output listed all four case IDs and reported successful AWS seeding. The PostgreSQL evidence migration was a separate earlier task; this script supplies case records and S3 delivery files only.

<!-- PAGE 69 | DESCRIBING THE CLOUD -->
# Dockerfile: pack exactly what the app needs

The Dockerfile starts with Python 3.12 slim, disables bytecode writes, enables unbuffered output, and sets `/app` as its working directory. It downloads an RDS CA bundle for the larger deployment path, even though the learning PostgreSQL connection uses no TLS.

It copies requirements before source so unchanged dependencies can reuse a build layer. It installs packages, creates an application user with UID 10001, and copies `app`, `scripts`, `data`, and SQL migration files.

```dockerfile
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app",
     "--host", "0.0.0.0", "--port", "8000"]
```

The CMD is line-wrapped for the book. The actual JSON array is one Dockerfile instruction. `USER` changes the runtime identity. `EXPOSE` documents the intended port; it does not publish the port on the host or open an AWS firewall.

`.dockerignore` excludes environment files and unnecessary local content from the build context. The explicit COPY instructions also avoid copying the whole project root. Neither rule justifies printing a secret during build.

Without the SQL COPY, the migration container would import Python successfully and then fail to find its schema file. Without scripts copied into the image, a new seed function added locally would not magically appear in a previously built image. That is why the image was rebuilt after adding the AWS seed script.

<!-- PAGE 70 | DESCRIBING THE CLOUD -->
# Build locally before the paid clock starts

```bash
# MAC, project root
docker build --platform linux/arm64 -t banking-risk:learning .
docker pull --platform linux/arm64 postgres:16-alpine
```

`build` executes Dockerfile steps. `--platform` targets the EC2 processor architecture, `-t` names the image/tag, and the final dot selects the current directory as build context. `pull` fetches the matching PostgreSQL image rather than building PostgreSQL ourselves.

Building on the Mac avoided spending paid EC2 time compiling/installing application dependencies. It did not upload an image to AWS. An image exists locally until explicitly transferred or pushed.

The observed loaded images later appeared as `banking-risk:learning` and `postgres:16-alpine`, with displayed sizes around 439 MB and 300 MB. Display sizes depend on Docker's reporting and shared layers; they need not equal the compressed archive's size.

If the architecture is wrong, a server can fail with an execution-format error. If the image is stale, a newly added Python module can be missing even while local source looks correct. A tag is a label, not an automatic sync mechanism.

The current image uses floating package constraints and base tags rather than a fully reproducible digest-pinned supply chain. The provider lock file solves one Terraform reproducibility problem; it does not lock every container dependency too.

<!-- PAGE 71 | DESCRIBING THE CLOUD -->
# Package images, not secrets

```bash
# MAC: prepare transport files
mkdir -p /private/tmp/banking-risk-learning
docker image save -o /private/tmp/banking-risk-learning/images.tar \
  banking-risk:learning postgres:16-alpine
gzip /private/tmp/banking-risk-learning/images.tar
tar -czf /private/tmp/banking-risk-learning/config.tar.gz \
  compose.learning.yaml
```

`docker image save` serialises both images and their layers. `gzip` compresses that archive, normally replacing `.tar` with `.tar.gz`. `tar -czf` creates a separate compressed archive containing just the Compose file.

This is not Docker container export: we want reusable images, not a snapshot of one container's writable state. The configuration archive deliberately excludes `.env.learning` and the Gemini key. The observed local compressed image package was about 227 MB.

Without packaging, the server would need a registry or another distribution route. Without careful file selection, an innocent-looking archive of the whole project might carry secrets, local state, or bulky virtual environments.

The temporary-folder Finder question was an operating-system navigation issue. It did not indicate an S3 permission failure. `open` works on the Mac; it is not a Linux deployment command.

Running the same gzip command again after success can fail because the uncompressed filename no longer exists. Check the file list rather than interpreting every repeat-run error as a broken deployment.

<!-- PAGE 72 | DESCRIBING THE CLOUD -->
# Log in as the right AWS identity

```bash
# MAC: browser-based project login
/opt/homebrew/bin/aws login --profile banking-risk --region us-east-1

# MAC: confirm the effective identity
/opt/homebrew/bin/aws sts get-caller-identity \
  --profile banking-risk --region us-east-1
```

The explicit Homebrew path selected CLI v2 rather than a different `aws` executable supplied by the Python environment or another installation. Earlier login used London; a named profile can still query another region explicitly.

Login opened a browser and obtained temporary credentials. STS returned an IAM-user ARN ending in `user/banking-risk-deployer`. It did not upload the Python project. Successful authentication means AWS knows who you are; policy authorisation decides which actions you can perform.

The optional prompt to configure AWS skills/MCP tooling was not needed to deploy the application. We selected no for that optional setup. The application's evidence MCP server is a separate concept.

The root-console confusion was resolved by opening Security credentials and seeing the explicit Root user badge. An account number or account name alone cannot distinguish root from an IAM user in the same account.

No root access keys were created. The EC2 application later obtained its own temporary credentials through its role, not by copying this Mac login profile onto the server.

<!-- PAGE 73 | DESCRIBING THE CLOUD -->
# Inspect existing networking before creating more

The discovery commands used `describe-vpcs`, `describe-subnets`, and `describe-route-tables`, with explicit profile/region, filters, and query projections. These inspect existing objects; they do not create a VPC or an instance.

```bash
# MAC: shortened, portable discovery example
aws ec2 describe-vpcs --profile banking-risk --region us-east-1 \
  --query 'Vpcs[].{VpcId:VpcId,Default:IsDefault}' --output table
```

`--query` selects response fields using JMESPath. It is not SQL executed against a database. `--filters` narrows the AWS API request. `--output table` is convenient for reading; JSON preserves nested route/association detail.

London initially showed four default subnets. Virginia showed six with `DefaultForAz=True`. The route-table response showed a main association and an active `0.0.0.0/0` route to an internet gateway. Subnets without explicit route-table associations inherit the main table.

`AutoPublicIP=True` alone does not prove internet routing. It controls address assignment, while the route table controls paths. The two facts need reading together.

London was a portfolio convenience, not a Barclays requirement. Virginia became the candidate for the reduced-cost experiment; we did not prove it globally cheapest for every possible workload. Architecture choices removed more cost than a region name could guarantee.

The default VPC itself has no additional VPC charge. Billable services and public addresses inside it are separate matters.

<!-- PAGE 74 | DESCRIBING THE CLOUD -->
# Four Terraform commands, four different effects

```bash
# MAC; use the actual Terraform executable available locally
terraform -chdir=infrastructure/learning init
terraform -chdir=infrastructure/learning fmt
terraform -chdir=infrastructure/learning validate
terraform -chdir=infrastructure/learning plan -out=learning.tfplan
```

`init` downloads/configures providers and backend support. `fmt` changes local whitespace/layout. `validate` checks configuration and provider schemas without proving account permissions or runtime health. `plan` reads remote information/state and proposes changes; it is not deployment.

The learner's terminal did not initially find `terraform` on PATH. We used `/private/tmp/banking-risk-terraform/terraform` as an explicit executable path. That repair selects an existing program; it is not another AWS service.

In the assistant's sandbox, local validation initially could not start provider plugins. Running the local check with approved access outside that sandbox succeeded. That tooling limitation did not imply that the user's AWS policy was invalid.

The AWS provider lock file records the installed provider and checksums. A valid configuration can still fail at apply because permissions depend on actual operations and resources. A successful plan can also precede a runtime failure if application setup is wrong.

Before each new saved plan, verify which root directory the command targets. Do not substitute the larger `infrastructure/terraform` root when following this smaller learning deployment.

<!-- PAGE 75 | DESCRIBING THE CLOUD -->
# Read a plan without being hypnotised by it

The observed plan said "15 to add, 0 to change, 0 to destroy." It listed one server, one security group, three tables, two queues, four S3-related resources, and four IAM-related resources. Fifteen Terraform resources are not fifteen running servers.

`known after apply` marks a value AWS will provide after creation. It does not mean the model is guessing. The AMI parameter was marked sensitive by the provider; a sensitivity label in a plan does not automatically make every other value harmless.

The plan later showed `permissions_boundary` on the server role. That was the specific evidence we wanted after the IAM correction. The startup script also appeared under user data, including the timer and installation commands.

```text
Plan: 15 to add, 0 to change, 0 to destroy.
Saved the plan to: learning.tfplan
```

A saved plan can contain configuration and sensitive values. Treat it as a private artifact, not a source-code teaching attachment. Do not publish it simply because it is not a `.env` file.

Changes to configuration require regenerating the saved plan. The final startup-script edit did not modify an already saved plan automatically. The book's screenshots and text-plan attachments document what was proposed; neither creates resources by being viewed.

The distinction between a proposed deletion plan and actual deletion becomes especially important on page 93.

<!-- PAGE 76 | DESCRIBING THE CLOUD -->
# Apply starts the remote story

```bash
# MAC: AWS WRITE, starts billable resources
terraform -chdir=infrastructure/learning apply learning.tfplan
```

When given a saved plan, apply executes it without asking for another yes. The plan review was the decision point. A bare `terraform apply` normally plans and prompts; these are different modes.

The first execution partially succeeded, then hit the VPC authorisation problem. Terraform recorded created resources; it did not roll them back automatically. We fixed the specific policy gap and planned again.

```text
Second plan: 2 to add, 0 to change, 0 to destroy.
Second apply: 2 added, 0 changed, 0 destroyed.
```

The second apply created the security group and EC2 instance. At that point compute/public-IP/disk usage began. The outputs supplied table names, queue URL, bucket, and instance ID.

Do not solve partial failures by deleting state, reusing a stale saved plan, or repeatedly launching resources by hand. First understand what succeeded and what remains.

The learner asked why the console showed no project before apply. Login and local Terraform files are not resource creation. After apply, the project appears across EC2, S3, DynamoDB, SQS, and IAM; AWS does not automatically create one universal folder containing the entire project in the console.

The successful apply still meant infrastructure ready, not application ready. Installing, uploading, configuring, seeding, and testing were the next necessary steps.

<!-- PAGE 77 | THE LIVE LEARNING SESSION -->
# Install the tunnel tool on the Mac

`session-manager-plugin --version` initially returned command not found. The AWS CLI can request a session, but the local plugin carries the interactive or port-forwarded connection.

The learning instructions downloaded AWS's signed Apple Silicon installer, installed it with macOS `installer`, and created a command symlink:

```bash
# MAC: local installation, not AWS provisioning
curl --fail --location \
  https://s3.amazonaws.com/session-manager-downloads/plugin/latest/mac_arm64/session-manager-plugin.pkg \
  -o /private/tmp/session-manager-plugin.pkg
sudo installer -pkg /private/tmp/session-manager-plugin.pkg -target /
sudo mkdir -p /usr/local/bin
sudo ln -s /usr/local/sessionmanagerplugin/bin/session-manager-plugin \
  /usr/local/bin/session-manager-plugin
session-manager-plugin --version
```

The long URL is intentionally wrapped in the PDF if necessary; do not insert spaces into an actual URL. The observed version was 1.2.936.0. The installer is for the Mac's architecture, not the Linux server's architecture.

`sudo` here uses your Mac login password, not AWS or Gemini credentials. Password entry does not echo. A preexisting symlink can produce File exists; check what executable is present before forcing replacement.

Without the plugin, CLI login can work while Session Manager still fails. The right repair is a local tool installation, not adding inbound SSH access to the server.

<!-- PAGE 78 | THE LIVE LEARNING SESSION -->
# Connect without copying access keys

```bash
# MAC: connect to the existing instance
aws ssm start-session --target <INSTANCE_ID> \
  --profile banking-risk --region us-east-1
```

Replace the placeholder with the instance output, and use the Homebrew executable path if needed. The resulting prompt belongs to EC2, even though the window still sits on your Mac.

Session Manager requires the local caller's permissions, the instance's role/agent, service connectivity, and a running managed instance. Opening port 22 is not part of this design.

The observed command started a named session and presented `sh-5.2$`. A temporary TargetNotConnected during startup can mean the agent is not ready; it should not be dismissed indefinitely without checking the instance and agent.

The server's IAM profile supplies temporary credentials to code on the host. We did not copy the Mac's `banking-risk` profile or create static AWS access keys on EC2. Therefore EC2-side commands use its role without `--profile banking-risk`.

Leaving an interactive session open does not imply the server stops when you close the window. Containers run independently in detached mode. The host continues until stopped, terminated, or shut down by its timer.

The user-facing Session Manager connection and the application's MCP stdio connection are unrelated tunnels at different layers. They share a general idea of controlled communication, but not credentials, protocols, or purposes.

<!-- PAGE 79 | THE LIVE LEARNING SESSION -->
# Check startup instead of guessing

```bash
# EC2: these inspect startup and tool availability
sudo cloud-init status --wait
sudo docker compose version
```

Cloud-init runs EC2 startup configuration, including our user-data script. `--wait` waits until that process reaches a result. The observed response was `status: done`, followed by `Docker Compose version v5.6.0`.

That check proved the startup process completed and the command was available. It did not prove the application containers were loaded or the database schema existed. Each check answers a specific question.

If startup failed, inspect cloud-init logs rather than repeatedly invoking a command that was never installed. Logs should be read narrowly so credentials or later environment-file content are not unnecessarily printed.

The timer check on page 65 happened before uploads. This order matters: copying packages can take time, and we wanted a confirmed backup shutdown rather than an unverified script promise.

Without startup inspection, a missing Compose binary might be blamed on Docker images, IAM, or network ports. With a small diagnostic chain, we can place the fault: operating-system setup first, images second, configuration third, application health fourth, external access fifth.

`systemctl` manages services and timers; `cloud-init` manages initial instance setup; `docker compose` manages application containers. They are three layers on the same server, not interchangeable names for "deployment."

<!-- PAGE 80 | THE LIVE LEARNING SESSION -->
# Permission denied was a Linux-user issue

The learner tried `cd /opt/banking-risk` from the initial SSM shell and got Permission denied. The directory existed with mode 0750 and owner/group ec2-user, while the session started as ssm-user.

```bash
# EC2: change user, then navigate
sudo -iu ec2-user
cd /opt/banking-risk
```

The prompt changed to an ec2-user/Linux-host prompt. This is evidence of a user change on the same remote host, not a new EC2 instance.

The fix preserved restrictive directory permissions instead of making the directory world-writable. Commands that require root, such as loading Docker images, still used sudo.

Some files extracted from a Mac archive showed numeric owner 501 and a Linux group name. That reflected source archive metadata. A normal readable Compose file was still usable. Ownership and mode need checking before deciding a warning is fatal.

An AWS IAM policy does not control whether a Linux user can `cd` into a directory. IAM controls AWS API operations. Linux ownership controls filesystem access. Docker permissions control access to the container engine. Confusing these permission systems leads to unnecessarily broad fixes.

If the program needs a file, ask three questions: is it on the right machine, is it at the expected path, and can the process's operating-system user read it? Only then ask whether a cloud API permission is relevant.

<!-- PAGE 81 | THE LIVE LEARNING SESSION -->
# S3 was our temporary delivery van

```bash
# MAC: AWS WRITE; upload packaged images
aws s3 cp /private/tmp/banking-risk-learning/images.tar.gz \
  s3://<PROJECT_BUCKET>/deployment/images.tar.gz \
  --profile banking-risk --region us-east-1
```

A second equivalent command uploaded `config.tar.gz`. `s3 cp` copies bytes between a local path and an S3 address. It does not start the images or execute the Compose file.

On EC2, we reversed the direction:

```bash
# EC2, application directory; uses the instance role
sudo aws s3 cp s3://<PROJECT_BUCKET>/deployment/images.tar.gz \
  images.tar.gz --region us-east-1
```

Another command downloaded the config archive. Both uploads and downloads printed completion messages in the transcript. The role had GetObject permission for project objects; the deployer had upload permission for the project bucket.

This learning route avoided setting up ECR publishing, but used the evidence bucket for deployment artifacts too. A production design would usually separate build artifacts and evidence with distinct access/retention rules.

Without the upload, the remote server cannot read a path under your Mac's `/private/tmp`. Without role-based access, someone might resort to copying long-lived keys onto the server. Without deliberate packaging, the transfer could accidentally include environment secrets.

Published bucket placeholders are not literal destinations. Future readers must use their own Terraform outputs and never replay historical account-specific addresses.

<!-- PAGE 82 | THE LIVE LEARNING SESSION -->
# Load an image; extract a configuration

```bash
# EC2, inside /opt/banking-risk
sudo docker image load --input images.tar.gz
sudo tar -xzf config.tar.gz
ls -l compose.learning.yaml
sudo docker image ls
```

`load` restores saved Docker images. `tar -xzf` extracts a gzip-compressed tar archive: x extracts, z decompresses gzip, and f names the archive. Neither command starts the API by itself.

The observed image-load output named both required images. The file listing confirmed the Compose YAML existed. The image listing showed the expected tags.

The warning `LIBARCHIVE.xattr.com.apple.provenance` came from macOS extended metadata in the archive. Linux tar ignored that unsupported attribute. We confirmed extraction by checking the file rather than treating a warning as either automatic disaster or automatic success.

Without `load`, Compose may try to pull a locally named image from a registry where it does not exist. Without extraction, the YAML path fails. Without inspecting tags, an image with a different name can look like a missing build even though its layers are present.

The archive and restored layers occupy disk space simultaneously. Our 16 GiB learning disk was a bounded choice for this small application, not a universal size guarantee. Clear unneeded archives after verification in a longer-lived setup; never delete the only remaining copy of an artifact you still need.

<!-- PAGE 83 | THE LIVE LEARNING SESSION -->
# Startup order: database, migration, seed

After the secret helper succeeded, we started PostgreSQL, ran the schema migration, then seeded AWS evidence. All commands ran in the EC2 application directory with the explicit private env file and learning Compose file.

```bash
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml up -d postgres
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml run --rm migrate
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml run --rm seed
```

The observed database container became healthy. Migration then reported schema/evidence readiness and the read-only reader. AWS seed printed CB-1001, CB-1002, CB-1003, and CB-2001 and preserved existing records.

`--env-file` tells Compose where to resolve its placeholders. It is not a request to publish that file. `-f` selects the correct YAML; leaving it out could start LocalStack instead of the cloud-facing application configuration.

Running seed before Terraform would fail because resources did not exist. Starting a worker before migration could fail database access. Re-running the secret generator would not correctly rotate an existing PostgreSQL role and is therefore blocked.

None of these initialisation commands calls Gemini. They do perform storage/database work and can consume ordinary AWS usage. "No model call" and "no remote cost" are not the same statement.

<!-- PAGE 84 | THE LIVE LEARNING SESSION -->
# Start services and read the HTTP response

```bash
# EC2: start existing application images
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml up -d --no-build api worker
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml ps
curl -i --max-time 10 http://127.0.0.1:8000/health
```

`--no-build` uses the images we already transferred. `ps` showed API, worker, and healthy PostgreSQL running. A worker image's exposed 8000 port in the listing did not mean the worker served a public API; only the API had a host loopback mapping.

The first pasted curl result appeared to show no body, so we requested headers with `-i` and a ten-second maximum wait. The observed response was HTTP/1.1 200 OK with `{"status":"ok"}`. The API logs also showed application startup complete.

```bash
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml logs --tail 30 api
```

`logs` inspects container output; `--tail 30` limits it to recent lines. We did not print the resolved Compose configuration or every secret-bearing environment value.

Without the health check, opening a browser through a broken tunnel can confuse application failure with access failure. Without `-i`, a small body without a final newline can merge into the next shell prompt and look missing.

<!-- PAGE 85 | THE LIVE LEARNING SESSION -->
# A tunnel starts on the computer with the browser

```bash
# MAC, new terminal tab; keep it running
aws ssm start-session --target <INSTANCE_ID> \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["8000"],"localPortNumber":["8001"]}' \
  --profile banking-risk --region us-east-1
```

The server listens on host loopback port 8000. The tunnel exposes a corresponding port 8001 on the Mac. We used 8001 to avoid colliding with the earlier local API on 8000.

The learner initially ran the Homebrew command inside EC2. Linux correctly said `/opt/homebrew/bin/aws` did not exist. Opening a new Mac tab fixed the location error. We did not open inbound API or SSH ports to fix it.

With the tunnel running, the browser opened `http://localhost:8001/docs` and displayed the Banking Risk Investigation API. That screenshot demonstrated remote application access through the local forwarding endpoint.

If the pages do not open, inspect the tunnel output and run `curl -i --max-time 10 http://127.0.0.1:8001/health` in another Mac tab. This separates tunnel startup from browser trouble.

Closing the tunnel stops browser reachability, not EC2 billing. A tunnel is an access path, not a process supervisor or a teardown command. Keep the server session and tunnel tab visibly distinct.

<!-- PAGE 86 | THE LIVE LEARNING SESSION -->
# Swagger is a remote control, not your application token

The docs page lists the real API routes and schemas. Expanding an endpoint shows its input form, example responses, and Execute control. The Authorize button supplies the bearer credential for protected calls.

```bash
# EC2: show ONLY the application's token mapping
sudo docker compose --env-file .env.learning \
  -f compose.learning.yaml exec -T api printenv API_TOKENS_JSON
```

`exec` runs a command in an already running service container. `-T` avoids allocating a pseudo-terminal for this one command. `printenv` asks for one named variable, not the entire environment.

The learner copied only the mapping's token key into Authorize, without quotes or the word Bearer. The token was not pasted back into chat. This instruction necessarily displays a sensitive application token in that user's terminal; it should not appear in the teaching artifact or a shared screenshot.

The route list includes health, submission, status, Markdown/PDF/JSON retrieval, review, feedback, and audit. `investigation_status` computes availability from a succeeded job with report metadata. `structured_draft` verifies the scoped stored key before reading JSON.

Without authorisation, protected endpoints return 401 even though `/health` works. That is intended. A working docs page is not evidence that every endpoint has been tested, and the generated curl example can include the bearer header, so share response panels rather than that curl command.

<!-- PAGE 87 | THE LIVE LEARNING SESSION -->
# Submit exactly one investigation

In Swagger, we expanded POST `/investigations`, selected Try it out, and supplied an Idempotency-Key plus a small JSON body:

```text
Idempotency-Key: aws-learning-cb1001-001
```

```json
{"case_id": "CB-1001"}
```

The nested API function `submit_investigation` delegates to the scoped service, sets a Location header, and returns job/result URLs. It does not synchronously run the model in the HTTP handler.

Observed: HTTP 202, `job_status: QUEUED`, `dispatch_pending: false`, and `reused: false`. That means this submission was accepted and dispatched rather than waiting in the outbox. It is not a completion announcement.

The historical job was `fb9d1fa0-37a5-5316-9589-40125cc84b76`. It is kept here as a harmless example identifier, not a current resource after teardown.

Click Execute once for the live test. If the submission response is uncertain, reuse the SAME key for that logical request. A new key intentionally creates a new job and can lead to another model call.

Without an idempotency header the API schema rejects the request. Without separating dispatch and completion, a learner could celebrate a queued message while a crashed worker had never processed it. The next check is therefore status, not another POST.

<!-- PAGE 88 | THE LIVE LEARNING SESSION -->
# Read status without creating work

The learner executed GET `/investigations/{job_id}/status` with the returned job ID. The API called the scoped service's `get_job` and returned the public status model.

```json
{
  "case_id": "CB-1001",
  "job_status": "SUCCEEDED",
  "attempt_count": 1,
  "dispatch_pending": false,
  "report_available": true,
  "report_status": "PENDING_HUMAN_REVIEW"
}
```

This is an abridged observed response, omitting only the repeated job ID. It establishes that the worker completed this job on its first recorded application attempt and published report metadata.

If status is RUNNING, waiting and repeating GET does not submit another investigation. If it is FAILED, inspect the existing job and bounded worker logs; do not blindly create new keys until a provider or storage problem is understood.

`SUCCEEDED` is a processing state. `PENDING_HUMAN_REVIEW` is a document-review state. The case's own `CREATED` status belongs to another lifecycle. A single word "status" is therefore not enough without naming which object it describes.

Without these distinctions, an analyst might interpret job success as approval to contest. The service prepares a draft. No code in the demonstrated workflow submits a claim to a payment network.

<!-- PAGE 89 | THE LIVE LEARNING SESSION -->
# Retrieve the saved report

GET `/investigations/{job_id}/report` returned HTTP 200 and Markdown. The service read the job-specific S3 key, not merely the case's most recent pointer. No Gemini call was needed to read the saved bytes.

The screenshot showed the preliminary-draft heading, generation timestamp, merchant, fictional-policy notice, and `GATHER_MORE_EVIDENCE`. Findings mentioned the delivery flag, agreed-address match, customer communication, and missing inspected evidence.

```text
Content-Type: text/markdown; charset=utf-8
Cache-Control: no-store
X-Report-Status: PENDING_HUMAN_REVIEW
```

Those headers described the observed response format and original draft state. They are not a legal compliance certificate. The `no-store` directive asks compatible caches not to retain it; it cannot prevent a user explicitly downloading or copying the document.

The report was traceable to source IDs and fictional policy versions. That is useful audit context. However, the displayed summary also called the stored `45000` value GBP without converting minor units. Reading the result, rather than stopping at the success flag, exposed a real semantic defect.

Without job-specific retrieval, an older job's report could drift when a later run updates the case pointer. Without preserving generation metadata, repeated reads might appear to be new analyses. A durable document plus a separate review history keeps those events distinguishable.

<!-- PAGE 90 | THE LIVE LEARNING SESSION -->
# A correct pipeline can print the wrong money

The case stores `amount_minor=45000` and `currency=GBP`. GBP uses 100 pence per pound, so this fixture represents GBP 450.00. The cloud report instead included "45000 GBP." That is a real error, not a harmless formatting preference.

The validators checked identity, allowed source IDs, recommendation, and shape. They did not deterministically check each numerical claim in free text. This error therefore passed the implemented checks while the job truthfully reported processing success.

For this known GBP case, an illustrative formatting calculation is:

```python
from decimal import Decimal
amount_major = Decimal(amount_minor) / Decimal(100)
display = f"GBP {amount_major:.2f}"
```

This is a proposed repair pattern, NOT a change applied while writing the book. A multicurrency system needs an authoritative currency/exponent mapping; do not assume every currency uses two decimal places.

A stronger design would render important money facts from structured fields, pass explicit unit labels to the model, and validate any model-generated monetary claims against source data. Add a meaningful regression test that catches the exact observed misstatement.

Then rerun the local baseline, relevant report tests, and a bounded live evaluation if necessary. Mark the existing downloaded report as a draft needing correction. Do not quietly rewrite history and claim the first cloud report was numerically perfect.

The key learning is precise: schema validity is not factual validity, and human review must examine the content, not just the colour of a success badge.

<!-- PAGE 91 | THE LIVE LEARNING SESSION -->
# Preserve the result before deleting the workshop

The report response had a Download button. Saving that Markdown on the Mac preserves evidence of the exercise before the S3 bucket is destroyed. The PDF route is another export option; reading it uses saved content rather than another inference.

For a complete record, a reader can retain the draft, the status response, a redacted architecture map, and the narrow relevant command outcomes. Do not retain API tokens in a screenshot of Swagger's generated curl.

The review API could record CHANGES_REQUESTED for the money-unit defect. This book does not invent a live review event that the learner did not demonstrate. It explains how that existing capability would be used.

```text
What we demonstrated:
  real AWS storage and queue, EC2-hosted application,
  Strands/Gemini drafting, saved report retrieval, cleanup.

What remained a limitation:
  factual amount wording, static auth, production hardening,
  live Bedrock and full scheme-rule eligibility.
```

A portfolio explanation becomes stronger when it names these boundaries. "Production-ready bank dispute engine" would overstate the work; "synthetic evidence-backed investigation prototype deployed and torn down on AWS" is accurate and still substantial.

Keeping the code locally means cleanup does not erase the learning. The container images also remain on the Mac unless removed separately. Cloud destruction is about remote resources and data, not automatically uninstalling development tools.

<!-- PAGE 92 | THE LIVE LEARNING SESSION -->
# Cost visibility is not cost control

The learner saw existing USD 1 and USD 5 budgets and a verified email recipient for an actual-cost threshold greater than USD 0.01. The screenshot showed no automated budget action. Notifications can be delayed; they do not stop the server at that threshold.

An earlier two-hour estimate used roughly USD 0.05 for t4g.small compute, one public IPv4 address, and a 16 GiB disk. That excluded service usage, transfer, taxes, and any paid model usage. It was a historical estimate, not an observed invoice or guaranteed maximum.

The home cost widget displayed Access denied. Its detailed message was "IAM user access not activated." Root can enable IAM access under account billing settings; individual billing permissions may also be needed. That visibility setting is separate from our deployment permissions and did not block the demonstrated application run.

The learner chose to postpone it. Do not interpret a denied widget as USD 0.00, and do not assume root is required for everyday application operation just because root can inspect billing.

Default VPCs and their basic networking do not incur a charge merely by existing. Public IPv4 addresses, EC2, disks, NAT gateways, and other selected services can. We did not create a NAT gateway in the learning root.

A defensible cost habit combines a small scoped deployment, monitoring, a verified shutdown backup, prompt destruction, and a later billing review. None alone is a universal hard cap.

<!-- PAGE 93 | THE LIVE LEARNING SESSION -->
# A deletion plan does not delete

```bash
# MAC, project root: preview cleanup
terraform -chdir=infrastructure/learning plan \
  -destroy -out=cleanup.tfplan
```

The expected and observed preview was "0 to add, 0 to change, 15 to destroy." The learner then asked whether everything had been terminated. The answer was no: at that moment only a deletion plan had been created.

```bash
# MAC: AWS DELETE, removes the reviewed deployment and data
terraform -chdir=infrastructure/learning apply cleanup.tfplan
```

Applying the saved cleanup plan executes deletion without another yes prompt. It can close the EC2 session and the port-forwarding tunnel because their server disappears.

The alternative `terraform destroy` builds a destroy plan interactively and normally asks for confirmation. Do not confuse that with applying a saved plan.

The S3 bucket's force-destroy setting allows its reports and deployment archives to be removed. Terminating the instance removes its root disk according to the configured block-device flag. IAM protection can still cause cleanup errors that need specific administrator review rather than deleting state to hide the problem.

The exact final destruction transcript was not pasted into the available chat. Later, the learner reported a terminated instance and missing project resources, and the local state snapshot now contains zero managed resources. Those are the available cleanup evidence, not a fabricated "15 destroyed" log.

<!-- PAGE 94 | THE LIVE LEARNING SESSION -->
# Verify absence, not just a comforting message

In Virginia, inspect EC2 instances and volumes, the project's security group, its S3 bucket, the three DynamoDB tables, and the two SQS queues. IAM roles are global rather than a regional table view.

An EC2 instance can remain listed as Terminated for a while; that is different from still Running or merely Stopped. The root disk should be gone, not left available. The project security group should be absent.

The security-group screenshot showed only `default` and `launch-wizard-1`; the project's group was missing. That screenshot verified one component, not the entire deployment. The later user statement supplied the wider confirmation.

Expected to remain: the preexisting VPC/subnets/routes, the IAM user, the two manually created managed policies, and budgets. They were not created by the learning Terraform root. Leave unrelated resources alone. Their presence is not proof that this project's billable server survives.

The local current state was checked read-only while writing this book and contained zero managed resource instances. This supports teardown but does not audit every account, region, or unrelated billable resource. Terraform backup files can still contain historical identifiers and secrets and were not published.

Already incurred usage can appear in billing later. Deleting resources prevents future resource usage; it does not erase past charges. "Cleanup complete" is a resource observation, not a promise that the final invoice must be exactly zero.

<!-- PAGE 95 | YOUR CODE MAP -->
# Find every application responsibility

Use the companion atlas for complete numbered source and all function entries. These are the main paths through it:

```text
app/config.py, context.py, local_aws.py
  settings, scoped identity, SDK connections
app/tools/evidence.py, agents/dispute_agent.py
  original two-tool learning path
app/services/evidence_repository.py, postgres.py, policies.py
  controlled evidence and policy retrieval
app/mcp_server.py, agents/platform_agent.py
  tool protocol, packet assembly, model drafting
app/reporting.py, services/report_store.py, pdf_report.py
  draft schemas, checks, storage, readable exports
app/services/job_store.py, queue_service.py, investigation_service.py
  durable requests, ownership, dispatch, scoped retrieval
app/worker.py
  processing and recovery orchestration
app/main.py, api/schemas.py, security.py, services/reviews.py
  HTTP, validation, authentication, review, audit
```

Nested functions are not lost in the atlas. It includes lifecycle/exception/route functions inside `create_app`, the MCP caller inside `collect_packet`, the PDF footer, and worker context-manager methods.

Exception classes such as LeaseLost, IdempotencyConflict, CaseNotFound, JobNotFound, and ReportUnavailable carry meaning even when their bodies are only a docstring or `pass`. They let callers distinguish business states from low-level SDK failures.

Start with the file solving your question, not the longest file. If you want to understand why one job was not generated twice, follow worker process -> JobStore claim/checkpoint/complete, rather than rereading every API endpoint.

<!-- PAGE 96 | YOUR CODE MAP -->
# Find every script and configuration family

Every Python script's `main()` is explained under its purpose in the companion. The short list below connects filenames to the lesson you need.

```text
check_evidence              -> call original tools directly
seed_platform / setup_worker-> local resources and fixtures
submit_investigation        -> durable request from CLI
receive_demo_job            -> inspect and acknowledge only
investigation_worker        -> polling entry point
replay_job                  -> completed-job duplicate exercise
read_report                -> original latest-report reader
dispatch_jobs              -> recover outbox dispatch
migrate_postgres            -> schema and read-only role
evaluate / evaluate_models  -> offline versus paid live checks
ingest_policies             -> optional Bedrock ingestion
seed_aws_learning           -> data-only AWS seed
configure_learning          -> private server config
build_architecture          -> offline HTML source map
```

`ingest_policies.main()` starts an explicitly selected Bedrock ingestion job and prints its ID. It was not run in the successful EC2/Gemini session.

`build_architecture.source_entry(path)` parses source with AST and extracts top-level functions/class members. Its `main()` gathers files and substitutes source data into an HTML template. It never imports application modules to discover functions, which avoids accidental model/AWS work. The preexisting diagram is an older dated snapshot, not the authoritative final deployment diagram.

Compose files describe different environments. Terraform files describe different deployment roots. SQL describes schema. Workflow YAML describes automation. Requirements describe packages. These files have different interpreters, so identical-looking punctuation can have different meanings.

<!-- PAGE 97 | YOUR CODE MAP -->
# Read tests as stories about failure

A test method's name usually states a promise. For example, `test_delete_failure_does_not_repeat_generation` means we simulate a queue-delete failure and verify that durable success prevents a second generation on redelivery.

The companion lists all tests and helper methods separately. Each includes its source span, called operations, and assertion examples. A setup helper creates the stage; a test's assertions explain what should remain true.

Useful test families to read together:

**Submission:** repeated/concurrent keys, conflicting fingerprints, missing cases, database failure, queue outage, and pending-scan pagination.

**Ownership:** competing claims, stale owners, heartbeat loss, long work, expired final attempts, and atomic completion.

**Recovery:** crash after checkpoint, storage retry, lost send acknowledgement, completed duplicates, malformed messages, and DLQ outcomes.

**Evidence and governance:** cross-merchant denial, read-only SQL, invented citations, refund safeguards, untrusted messages, PDF labels, reviewer role, and review versions.

Removing a guard and seeing a relevant test fail is a useful local experiment, but do it in an isolated copy with stubbed generation and isolated LocalStack resources. Do not rehearse destructive failure experiments on live customer data or a running paid session.

Skipping integration tests because their environment flags are unset is not the same as passing them. A small green unit-test summary needs reading alongside which tests actually ran and which dependencies were real.

<!-- PAGE 98 | YOUR CODE MAP -->
# The larger design and CI are future roads

The original Terraform root includes `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `monitoring.tf`, `release.tf`, and `knowledge_base.tf`. The atlas inventories every resource/data/variable/output block, with numbered source, so none is mistaken for a Python function.

The optional knowledge-base file defines Bedrock retrieval infrastructure, policy storage/vector resources, and ingestion prerequisites. `release.tf` defines optional GitHub OIDC release permissions. `monitoring.tf` adds alarms. The core root defines ECS/RDS/ALB and associated storage/security.

The edited original root contains Gemini and learning-mode additions, but its private networking/certificate prerequisites remain significant. It was NOT applied in this learning session.

`.github/workflows/ci.yml` describes Python checks, an optional LocalStack/PostgreSQL integration job, a container build, and Terraform validation. It currently targets the larger Terraform root, not a complete validation pipeline for the new learning root. Reading YAML is not proof that GitHub ran it.

`deploy.yml` is manually triggered and publishes an ARM64 image to ECR through an OIDC-assumed role. It does not automatically run Terraform apply. These workflows were not demonstrated on GitHub in the chat.

Redis, a separate fraud module, a production dashboard, real scheme-rule eligibility, managed identity rotation, total inference deadlines, and payment-network submission remain outside the demonstrated finished slice. A good engineer can distinguish a road map from the road already travelled.

<!-- PAGE 99 | KEEP THIS REPAIR CARD -->
# Match the symptom to the layer

**No module named google:** provider dependency missing in the active Python environment. Check interpreter and extras; do not change EC2 firewall rules.

**Provider model 404:** unavailable model ID/account eligibility. The attachment records a provider-suggested replacement at that time, not a permanent universal model catalogue.

**Terraform command not found:** executable PATH/location issue. Use the downloaded executable or install it deliberately; AWS permissions do not fix your shell search path.

**QUEUE_URL missing:** Compose interpolation found an empty setting. Restore the intended placeholder for validation, then use the real output before runtime.

**CreateSecurityGroup denied on VPC:** IAM authorisation for the parent resource was missing. Apply the narrow VPC statement and replan after partial creation.

**cd Permission denied:** wrong Linux user for a restricted directory. Switch to ec2-user; do not make the directory world-writable.

**Mac command missing on EC2:** wrong terminal room. Start the forwarding session on the Mac.

**Tar provenance warning:** unsupported Mac metadata. Confirm file extraction before deciding whether it failed.

**HTTP 202 plus example 422:** successful executed response above documentation examples. Poll the returned job rather than resubmitting blindly.

**Cost widget denied:** billing IAM access/permissions, not a hidden proof of zero charges. **Destroy plan only:** preview, not deletion. **Report wrong units:** content-quality bug, even if status says SUCCEEDED.

<!-- PAGE 100 | REFERENCES AND NEXT READING -->
# The workshop is gone; the understanding stays

The project taught a complete small loop: retrieve evidence, draft carefully, persist reliably, serve it to the right user, deploy briefly, and remove the resources. Keep that loop in your head before memorising service names.

Authoritative reference links below support the mechanisms discussed; product versions, eligibility, and prices can change. They are not a replacement for the observed project evidence.

- [Boto3 DynamoDB get_item response](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/dynamodb/table/get_item.html)
- [Strands Agents documentation](https://strandsagents.com/latest/documentation/)
- [MCP architecture](https://modelcontextprotocol.io/docs/learn/architecture)
- [SQS visibility and duplicate delivery](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html)
- [IAM policy size limits](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_iam-quotas.html)
- [IAM permissions boundaries](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html)
- [VPC security-group permission examples](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-policy-examples.html)
- [Terraform apply and saved plans](https://developer.hashicorp.com/terraform/cli/commands/apply)
- [AWS Session Manager on macOS](https://docs.aws.amazon.com/systems-manager/latest/userguide/install-plugin-macos-overview.html)
- [Docker Compose installation](https://docs.docker.com/compose/install/linux/)
- [AWS billing IAM access](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/control-access-billing.html)
- [VPC pricing and public addresses](https://aws.amazon.com/vpc/pricing/)
- [EBS pricing](https://aws.amazon.com/ebs/pricing/)
- [EC2 On-Demand pricing](https://aws.amazon.com/ec2/pricing/on-demand/)

Your next local task: repair the GBP-unit presentation and add a regression test. Then trace CB-1001 aloud from request to evidence to report. You can practise that explanation without paying to recreate EC2.

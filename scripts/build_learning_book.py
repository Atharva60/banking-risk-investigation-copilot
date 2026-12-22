"""Build the offline, exactly 100-page teaching book and source companions.

Does not import the application, read private env files, or call AWS/models.
"""
import ast
import hashlib
import html
import json
import re
import textwrap
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Flowable, Paragraph, Spacer

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / 'output/book'
PDF = ROOT / 'output/pdf/from_case_number_to_ai_report.pdf'
MANUSCRIPT = ROOT / 'docs/book/manuscript.md'
NOTES = ROOT / 'docs/book/function_notes.json'
ACCOUNT = '306253146166'

RESOURCE_NOTES = {
    'aws_instance': 'A real virtual computer. Without it this learning deployment has no host for Docker; while running it incurs compute usage.',
    'aws_security_group': 'A stateful network firewall. Read ingress and egress separately; removing restrictions can expose the application or database.',
    'aws_iam_role': 'A temporary assumable AWS identity. Trust selects who may assume it; permissions and boundary limit what it may do.',
    'aws_iam_instance_profile': 'Connect the EC2 server to its role. Without this association SDK code on the host lacks the intended instance credentials.',
    'aws_iam_role_policy': 'Grant inline permissions to the named role. Resource scopes and conditions matter more than a friendly policy name.',
    'aws_iam_role_policy_attachment': 'Attach a managed permission policy to a role. The server boundary can still limit its effective permissions.',
    'aws_s3_bucket': 'Object container for evidence/reports or policy documents. force_destroy deliberately permits destructive cleanup of contents.',
    'aws_s3_bucket_policy': 'Resource-level access rules. This project includes a deny for requests without secure transport; not all statements are permission grants.',
    'aws_s3_bucket_public_access_block': 'Block public-access paths independently of object naming. Without it later ACL/policy mistakes have fewer safeguards.',
    'aws_s3_bucket_server_side_encryption_configuration': 'Declare how stored objects are encrypted. Encryption does not replace access controls or remove key-management costs.',
    'aws_s3_bucket_versioning': 'Keep object versions in the larger design. Old versions survive normal overwrites and require deliberate storage/cleanup handling.',
    'aws_s3_object': 'Publish a specific object such as a fictional policy passage or metadata. A bucket alone contains no document.',
    'aws_dynamodb_table': 'Create keyed durable records. Key definitions, billing mode and encryption are infrastructure; seed scripts insert the example data.',
    'aws_sqs_queue': 'Create a waiting line or dead-letter queue. Visibility, receive wait, retention and redrive solve different workflow problems.',
    'aws_sqs_queue_redrive_allow_policy': 'Control which source queues can use a dead-letter queue. It is separate from sending a new investigation.',
    'aws_db_instance': 'Provision the larger design\'s managed PostgreSQL database, not the Docker database used on EC2. It can bill while waiting for the application.',
    'aws_db_subnet_group': 'Tell RDS which subnets may host the database. It creates neither the subnets nor their routes.',
    'aws_ecs_cluster': 'Logical home for ECS workloads in the larger design. It does not by itself start API/worker containers.',
    'aws_ecs_task_definition': 'Describe container image, command, environment, resource size and roles. Missing secrets/images can prevent tasks from starting.',
    'aws_ecs_service': 'Keep the desired ECS task count running and attach network/load-balancer configuration. This managed orchestration was not applied in the learning run.',
    'aws_ecr_repository': 'Store published application images in the larger release design. The learning run transferred saved images through S3 instead.',
    'aws_ecr_lifecycle_policy': 'Bound retained image count. It is not a universal cost cap and does not clean unrelated repositories.',
    'aws_lb': 'A load balancer in the larger HTTPS deployment. Its absence in the learning root removes this separate running component.',
    'aws_lb_listener': 'Define the incoming protocol/port, certificate and forwarding action. A TLS listener needs a matching validated certificate.',
    'aws_lb_target_group': 'Describe API backends and health checks for the load balancer. Health-check success is not full evidence/model readiness.',
    'aws_kms_key': 'Customer-managed encryption key in the larger design. Deletion has a waiting period and requires understanding dependent ciphertext.',
    'aws_secretsmanager_secret': 'Define a managed secret container and lifecycle. It is different from a plaintext environment file on the temporary EC2 host.',
    'aws_secretsmanager_secret_version': 'Store a value/version in a managed secret. Terraform-managed values can also be present in sensitive state.',
    'aws_cloudwatch_log_group': 'Store service logs with a retention rule. The learning session inspected Docker logs instead of proving this larger log pipeline.',
    'aws_cloudwatch_metric_alarm': 'Evaluate a metric threshold and notify through configured actions. An alarm alone does not guarantee automatic resource shutdown.',
    'aws_sns_topic': 'A notification channel. Messages need subscribed recipients and relevant service permissions to become useful alerts.',
    'aws_sns_topic_subscription': 'Connect an email recipient to notifications; email subscriptions require confirmation.',
    'aws_budgets_budget': 'Describe spending monitoring/notifications in the larger root. It is not an account-wide enforced maximum spend.',
    'aws_bedrockagent_knowledge_base': 'Define optional managed retrieval infrastructure; it does not prove account model access or completed ingestion.',
    'aws_bedrockagent_data_source': 'Connect a knowledge base to documents that still need explicit ingestion.',
    'aws_s3vectors_vector_bucket': 'Optional vector storage for the larger policy-retrieval design, not the evidence bucket in the learning deployment.',
    'aws_s3vectors_index': 'Describe vector dimensions/distance configuration. Retrieval quality still depends on source documents and ingestion.',
    'random_id': 'Generate a persisted naming suffix. It helps avoid collisions but is not user authentication.',
    'random_password': 'Generate a secret value for configured infrastructure. Sensitive output/state handling remains necessary.'
}


def sanitise(text):
    """Redact personal/account-specific values; never read private env files."""
    text = text.replace(ACCOUNT, '<ACCOUNT_ID>')
    text = text.replace('/Users/atharva', '/Users/learner')
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', '<EMAIL>', text)
    text = re.sub(r'AIza[A-Za-z0-9_-]{20,}', '<REDACTED_API_KEY>', text)
    text = re.sub(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b', '<REDACTED_ACCESS_KEY>', text)
    return text


def page_records():
    raw = MANUSCRIPT.read_text()
    chunks = re.split(r'<!-- PAGE (\d+) \| (.*?) -->', raw)[1:]
    pages = []
    for number, part, body in zip(chunks[::3], chunks[1::3], chunks[2::3]):
        title = re.search(r'^# (.+)$', body, re.M).group(1)
        pages.append(dict(number=int(number), part=part, title=title, body=body.strip()))
    assert [p['number'] for p in pages] == list(range(1, 101))
    return pages


def source_paths():
    result = []
    for folder in ('app', 'scripts', 'tests'):
        result.extend(p for p in (ROOT / folder).rglob('*.py')
                      if p.name != 'build_learning_book.py')
    result.extend((ROOT / 'infrastructure').rglob('*.tf'))
    result.extend((ROOT / 'infrastructure').rglob('*.sql'))
    result.extend((ROOT / 'infrastructure/learning').glob('*.sh'))
    result.extend((ROOT / '.github/workflows').glob('*.yml'))
    result.extend((ROOT / 'data').glob('*.json'))
    result.extend(ROOT / name for name in (
        'Dockerfile', 'compose.yaml', 'compose.app.yaml', 'compose.learning.yaml',
        'requirements.txt', 'requirements-dev.txt', '.dockerignore', '.gitignore',
        'README.md', 'PROJECT_BRIEF.md', 'API_LESSON.md', 'WORKER_LESSON.md'))
    result.extend((ROOT / 'docs').glob('*.md'))
    return sorted(set(result))


def functions(source):
    """Walk all nested functions/methods without importing executable code."""
    tree = ast.parse(source)
    results = []

    class Walk(ast.NodeVisitor):
        def __init__(self):
            self.scope = []

        def visit_ClassDef(self, node):
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        def visit_FunctionDef(self, node):
            start = min([node.lineno] + [x.lineno for x in node.decorator_list])
            calls = sorted({ast.unparse(n.func) for n in ast.walk(node)
                            if isinstance(n, ast.Call)})
            assertions = [ast.unparse(n) for n in ast.walk(node)
                          if isinstance(n, ast.Assert)]
            assertions += [ast.unparse(n) for n in ast.walk(node)
                           if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                           and n.func.attr.startswith('assert')]
            results.append(dict(name='.'.join(self.scope + [node.name]),
                                line=start, end=node.end_lineno, calls=calls,
                                assertions=assertions[:5], doc=ast.get_docstring(node) or ''))
            self.scope.append(node.name)
            self.generic_visit(node)
            self.scope.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

    Walk().visit(tree)
    return sorted(results, key=lambda x: x['line'])


def line_hint(line):
    """Small syntax explanations, separated from the semantic function notes."""
    t = line.strip()
    if not t:
        return 'Blank line: readability only; removing it normally changes no behaviour.'
    if t.startswith(('#', '//')):
        return 'Comment: explains intent; the interpreter does not execute it.'
    if t.startswith(('from ', 'import ')):
        return 'Import a dependency/name. An unavailable package fails here before later operations.'
    if t.startswith('@'):
        return 'Decorator: registers or wraps the following function/class.'
    if t.startswith(('def ', 'async def ')):
        return 'Define a callable; its body runs when invoked, not merely because it is defined.'
    if t.startswith('class '):
        return 'Define a class/type used to group behaviour, state, or validation fields.'
    if t.startswith('return'):
        return 'Return a value and end this function path. Following statements on this path do not run.'
    if t.startswith(('raise ', 'raise')):
        return 'Stop this path with an exception; the caller must handle it or report failure.'
    if t.startswith('if '):
        return 'Guard/branch: evaluate the condition before entering the indented block.'
    if t.startswith(('elif ', 'else:')):
        return 'Alternative path when an earlier condition did not select its block.'
    if t.startswith(('for ', 'while ')):
        return 'Repeat work for items or while a condition holds; read its bounds and exit paths.'
    if t.startswith(('with ', 'async with ')):
        return 'Context manager: enter a scoped resource and clean up when the block exits.'
    if t.startswith('try:'):
        return 'Begin an operation whose failures have explicit handling below.'
    if t.startswith('except'):
        return 'Handle the specified failure class; inspect which failures are re-raised.'
    if t.startswith('finally:'):
        return 'Cleanup/restoration runs whether the preceding block succeeded or failed.'
    if t.startswith(('resource ', 'data ', 'variable ', 'output ', 'provider ')):
        return 'Terraform declaration: describes configuration; remote mutation happens only through apply.'
    if 'ConditionExpression' in t or 'permissions_boundary' in t:
        return 'Boundary/condition: this restricts when the operation may succeed; removing it changes guarantees.'
    if t.startswith(('COPY ', 'FROM ', 'RUN ', 'USER ', 'CMD ', 'ENV ', 'ADD ', 'EXPOSE ', 'WORKDIR ')):
        return 'Dockerfile instruction: controls image build or runtime defaults; EXPOSE alone publishes no port.'
    if t.startswith(('assert ', 'self.assert')):
        return 'Test expectation: a mismatch should fail the test instead of silently passing.'
    if t in ('}', ']', ')', '},', '],', '):'):
        return 'Close the surrounding expression/block; deleting delimiters can break parsing.'
    if t.startswith(('"""', "'''")):
        return 'Documentation string boundary: provides explanatory text for a module/class/function.'
    if t.startswith(('break', 'continue', 'yield')):
        return 'Control flow: changes iteration or yields a value; inspect the enclosing loop/context.'
    return 'Read this expression with the enclosing function/block note above; adjacent continuation lines form one operation.'


def explain_function(path, item, notes):
    known = notes.get(path, {}).get(item['name'])
    if known:
        return known
    name = item['name'].split('.')[-1]
    if path.startswith('tests/'):
        if name.startswith('test_'):
            return ('Regression scenario: ' + name[5:].replace('_', ' ') +
                    '. Read the assertions below as the exact tested promises. This source listing does not claim the test was rerun for the book.')
        if name in ('setUp', 'setUpClass'):
            return 'Prepare isolated test fixtures/clients/resources before the test(s). Removing setup prevents later assertions from exercising the intended starting state.'
        if name in ('tearDown', 'tearDownClass'):
            return 'Clean the isolated test resources after the scenario(s); without cleanup, local test data can interfere with later runs.'
        return ('Test helper ' + name + ': stage the controlled input, replacement client, or failure used by the surrounding test. Its calls and exact source are below; it is not a production entry point.')
    raise ValueError(f'Missing authored production function explanation: {path}:{item["name"]}')


def make_sources():
    notes = json.loads(NOTES.read_text())
    sources = []
    for path in source_paths():
        relative = str(path.relative_to(ROOT))
        raw = path.read_text()
        items = functions(raw) if path.suffix == '.py' else []
        for item in items:
            item['explanation'] = explain_function(relative, item, notes)
        declarations = re.findall(
            r'^(resource|data|variable|output|provider)\s+"([^"]+)"(?:\s+"([^"]+)")?', raw, re.M)
        sources.append(dict(path=relative, text=sanitise(raw),
                            sha256=hashlib.sha256(raw.encode()).hexdigest(),
                            functions=items, declarations=declarations))
    return sources


def evidence_records():
    """Observations from the embedded images; not invented pixel reproductions."""
    rows = [
        (18, 'Billing home: USD 0.00, existing budgets', 'Displayed rounded costs and budget status, not a guaranteed future free tier.'),
        (18, 'Credits screen: USD 0.00, no active credits', 'No visible promotional balance; do not assume all services are free.'),
        (18, 'Bedrock workbench with Nova Micro selected', 'The intended playground was reached; no successful inference yet.'),
        (18, 'Workbench error 400: Operation not allowed', 'Model invocation failed; screen alone does not isolate every possible cause.'),
        (18, 'Support dashboard with description box', 'Support workflow shown; not evidence of an account restriction being removed.'),
        (18, 'Support AI: ten checks, unable to recommend', 'Automated troubleshooting did not resolve the request.'),
        (60, 'ReadOnlyAccess policy selection', 'Initial discovery policy, not deployment authority.'),
        (72, 'SignInLocalDevelopmentAccess selection', 'Browser-based local development sign-in capability selected.'),
        (60, 'Three-policy summary including IAMUserChangePassword', 'Password-change policy present; unrelated to model inference or cloud spend caps.'),
        (72, 'AWS CLI login output and optional tooling prompt', 'Profile updated for the project IAM user; optional skill setup not required.'),
        (72, 'STS user ARN', 'Terminal identity was the deployer IAM user, not root.'),
        (73, 'London default VPC output', 'A preexisting default VPC was listed, not created.'),
        (73, 'Four London subnets', 'Default-looking subnet list; public-IP assignment alone does not prove routing.'),
        (60, 'IAM user with only the original three policies', 'No project deployment policy attached at that time.'),
        (72, 'Account drop-down showing account name/ID', 'Account identity alone did not conclusively distinguish root from IAM.'),
        (58, 'Security credentials page with Root user badge', 'Root browser identity confirmed; MFA visible and zero root access keys shown.'),
        (59, 'Boundary review: six services', 'Agent messaging permissions plus project evidence operations; not EC2 administrative FullAccess.'),
        (59, 'Boundary policy created, Used as None', 'Policy existed but was not yet referenced by the server role.'),
        (60, 'Deployment policy review with explicit IAM deny', 'Protective deny statements intentionally present.'),
        (60, 'Both customer managed policies listed', 'Two policies created; only deployment policy belongs on the user.'),
        (60, 'User with four attached policies', 'Deployment policy attached alongside the original three.'),
        (92, 'Budget list: USD 1 and USD 5', 'Existing monitoring objects; neither is a spending cap.'),
        (92, 'Verified budget email and actual cost > USD 0.01', 'Recipient verified and threshold configured; no automatic action shown.'),
        (92, 'Cost and usage widget: Access denied', 'Cost visibility failure, not a statement of zero usage.'),
        (92, 'Detailed denial: IAM user access not activated', 'Identified account-level billing-access prerequisite.'),
        (92, 'Account page as IAM user with denied settings', 'Top-right deployer name showed the user had not switched to root for that setting.'),
        (62, 'Policy review after VPC permission edit', 'Summary alone did not expose the precise new statement; fresh operation was still needed.'),
        (94, 'Security groups: default and launch-wizard-1', 'Project group absent from that list; unrelated groups were left alone.'),
        (94, 'Security-group rule counts', 'Rule counts for remaining groups did not prove whole-project teardown.'),
        (86, 'Swagger API page with Authorize and routes', 'Remote docs reachable through the local tunnel.'),
        (87, 'Executed POST: 202, QUEUED, dispatch_pending false', 'Submission accepted and dispatched; not yet proof of completed investigation.'),
        (35, 'Swagger example 422 panel', 'Documentation example, not the observed successful request outcome.'),
        (88, 'Status: SUCCEEDED, attempt 1, report available', 'Recorded successful processing and preliminary review state.'),
        (89, 'Markdown report: HTTP 200 and source references', 'Report retrieval succeeded; visible prose also exposed the minor-unit defect.')
    ]
    return [dict(id=f'S{i:02}', page=p, observation=o, interpretation=n)
            for i, (p, o, n) in enumerate(rows, 1)]


def inline(text):
    escaped = html.escape(text)
    escaped = re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',
                     lambda m: f'<a href="{m[2]}" color="#096d78">{m[1]}</a>', escaped)
    escaped = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', escaped)
    escaped = re.sub(r'`([^`]+)`', r'<font name="BookMono" size="10">\1</font>', escaped)
    return escaped


def blocks(body):
    result, paragraph, code = [], [], None

    def flush():
        if paragraph:
            result.append(('paragraph', ' '.join(paragraph)))
            paragraph.clear()

    for line in body.splitlines():
        if line.startswith('```'):
            flush()
            if code is None:
                code = []
            else:
                result.append(('code', '\n'.join(code)))
                code = None
        elif code is not None:
            code.append(line)
        elif not line.strip():
            flush()
        elif line.startswith('# '):
            flush()
            result.append(('title', line[2:]))
        elif line.startswith('## '):
            flush()
            result.append(('subtitle', line[3:]))
        elif line.startswith('- '):
            flush()
            result.append(('bullet', line[2:]))
        else:
            paragraph.append(line)
    flush()
    return result


class CodeBlock(Flowable):
    def __init__(self, text, font_size=8.4):
        super().__init__()
        self.text = text
        self.size = font_size

    def wrap(self, width, available):
        self.width = width
        max_chars = int((width - 22) / (self.size * .61))
        self.lines = []
        for line in self.text.splitlines():
            self.lines.extend(textwrap.wrap(line.expandtabs(4), max_chars,
                                           replace_whitespace=False,
                                           drop_whitespace=False,
                                           break_long_words=True,
                                           break_on_hyphens=False) or [''])
        self.height = len(self.lines) * (self.size + 3) + 20
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(colors.HexColor('#eff4f6'))
        c.roundRect(0, 0, self.width, self.height, 6, fill=1, stroke=0)
        c.setFillColor(colors.HexColor('#183947'))
        c.setFont('BookMono', self.size)
        y = self.height - 14 - self.size
        for line in self.lines:
            c.drawString(11, y, line)
            y -= self.size + 3


def register_fonts():
    fonts = Path('/System/Library/Fonts/Supplemental')
    for name, filename in [('BookBody', 'Arial.ttf'), ('BookBold', 'Arial Bold.ttf'),
                           ('BookMono', 'Courier New.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(fonts / filename)))
    pdfmetrics.registerFontFamily('BookBody', normal='BookBody', bold='BookBold',
                                 italic='BookBody', boldItalic='BookBold')


def build_pdf(pages):
    register_fonts()
    PDF.parent.mkdir(parents=True, exist_ok=True)
    width, height = 595.276, 841.89
    c = canvas.Canvas(str(PDF), pagesize=(width, height), pageCompression=1)
    c.setTitle('From a Case Number to an AI Report - 100 teaching pages')
    c.setAuthor('Prepared for Atharva from the project learning record')
    c.setSubject('Python, Strands, MCP, FastAPI, Docker, AWS and Terraform explained from a real synthetic project')
    metrics = []
    for page in pages:
        c.setFillColor(colors.HexColor('#132d3b'))
        c.rect(0, height - 12, width, 12, fill=1, stroke=0)
        c.setFillColor(colors.HexColor('#096d78'))
        c.setFont('BookBold', 9)
        c.drawString(48, height - 40, page['part'])
        c.setFillColor(colors.HexColor('#657780'))
        c.setFont('BookBody', 8)
        c.drawRightString(width - 48, height - 40, f'LESSON {page["number"]:02d}')
        c.setStrokeColor(colors.HexColor('#d7e0e4'))
        c.line(48, 46, width - 48, 46)
        c.setFont('BookBody', 8)
        c.drawString(48, 30, 'FROM A CASE NUMBER TO AN AI REPORT')
        c.drawRightString(width - 48, 30, f'{page["number"]} / 100')
        c.bookmarkPage(f'page-{page["number"]}')
        c.addOutlineEntry(f'{page["number"]:03d}  {page["title"]}', f'page-{page["number"]}', level=0)
        parsed = blocks(sanitise(page['body']))
        fitted = False
        for font_size in (12.2, 11.9, 11.6, 11.3, 11):
            body_style = ParagraphStyle('body', fontName='BookBody', fontSize=font_size,
                                        leading=font_size * 1.42, textColor=colors.HexColor('#233945'),
                                        spaceAfter=9, alignment=TA_LEFT)
            title_style = ParagraphStyle('title', fontName='BookBold', fontSize=24,
                                         leading=28, textColor=colors.HexColor('#132d3b'), spaceAfter=18)
            sub_style = ParagraphStyle('sub', parent=body_style, fontName='BookBold',
                                       fontSize=14, leading=19, textColor=colors.HexColor('#096d78'))
            story = []
            for kind, text in parsed:
                if kind == 'code':
                    story.extend([CodeBlock(text, 9.2), Spacer(1, 10)])
                else:
                    style = title_style if kind == 'title' else sub_style if kind == 'subtitle' else body_style
                    story.append(Paragraph(('&#8226; ' if kind == 'bullet' else '') + inline(text), style))
            sizes = []
            for flow in story:
                _, h = flow.wrap(width - 96, height)
                sizes.append(h + flow.getSpaceBefore() + flow.getSpaceAfter())
            used = sum(sizes)
            if used <= height - 130:
                fitted = True
                break
        if not fitted:
            raise ValueError(f'Page {page["number"]} overflows: {used:.1f}')
        y = height - 65
        for flow, total in zip(story, sizes):
            y -= flow.getSpaceBefore()
            flow.drawOn(c, 48, y - flow.height)
            y -= flow.height + flow.getSpaceAfter()
        if page['number'] == 1:
            # A vector desk-to-cloud illustration, kept below the cover text.
            diagram_y = max(80, y - 95)
            for x, label, sub in [(48, 'EVIDENCE', 'Read'), (223, 'AGENT', 'Draft'), (398, 'HUMAN', 'Review')]:
                c.setFillColor(colors.HexColor('#eff4f6'))
                c.roundRect(x, diagram_y, 148, 65, 8, fill=1, stroke=0)
                c.setFillColor(colors.HexColor('#096d78'))
                c.setFont('BookBold', 12)
                c.drawString(x + 13, diagram_y + 38, label)
                c.setFont('BookBody', 10)
                c.drawString(x + 13, diagram_y + 18, sub)
            c.setStrokeColor(colors.HexColor('#096d78'))
            for x in (198, 373):
                c.line(x, diagram_y + 32, x + 20, diagram_y + 32)
        diagrams = {
            4: [('API', 'Accept'), ('SQS', 'Wait'), ('WORKER', 'Investigate'), ('S3', 'Save')],
            16: [('DYNAMODB', 'Cases and jobs'), ('S3', 'Documents'), ('POSTGRESQL', 'Evidence read model')],
            27: [('CLAIM', 'New owner token'), ('RENEW', 'Keep valid lease'), ('COMPLETE', 'Check same owner')],
            55: [('LARGER ROOT', 'ECS / RDS / ALB'), ('LEARNING ROOT', 'EC2 / Docker / SSM')],
            85: [('MAC :8001', 'Browser'), ('SSM TUNNEL', 'Encrypted session'), ('EC2 :8000', 'Loopback API')],
            93: [('PLAN -DESTROY', 'Preview only'), ('APPLY PLAN', 'Execute deletion'), ('VERIFY', 'Check leftovers')]
        }
        if page['number'] in diagrams:
            cards = diagrams[page['number']]
            gap, available = 13, width - 96
            card_width = (available - gap * (len(cards)-1)) / len(cards)
            base = max(80, y - 105)
            for j,(label,sub) in enumerate(cards):
                x = 48 + j*(card_width+gap)
                c.setFillColor(colors.HexColor('#eff4f6'))
                c.roundRect(x, base, card_width, 65, 6, fill=1, stroke=0)
                c.setFillColor(colors.HexColor('#096d78'))
                c.setFont('BookBold', 9)
                c.drawString(x+9,base+40,label)
                c.setFont('BookBody',8)
                c.drawString(x+9,base+20,sub)
                if j<len(cards)-1:
                    c.setStrokeColor(colors.HexColor('#096d78'))
                    c.line(x+card_width+2,base+33,x+card_width+gap-2,base+33)
        metrics.append(dict(page=page['number'], title=page['title'],
                            font_size=font_size, content_height=round(used, 1),
                            words=len(page['body'].split())))
        c.showPage()
    c.save()
    return metrics


CSS = '''
body{margin:0;background:#eef3f5;color:#203744;font:17px/1.65 system-ui,sans-serif}
main{max-width:1040px;margin:auto;padding:36px}h1,h2,h3{line-height:1.2;color:#132d3b}
h1{font-size:36px}h2{font-size:27px}h3{font-size:20px}a{color:#096d78}
article,section.file{background:white;padding:36px;margin:24px 0;border-radius:12px}
pre{background:#eff4f6;padding:18px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.6 monospace}
code{font-size:.9em}.meta{color:#657780;font-size:14px}.function{border-left:4px solid #0b7c83;padding:10px 20px;margin:24px 0}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;border:1px solid #dbe4e8;vertical-align:top;text-align:left}
td.lineno{width:42px;color:#657780;font-family:monospace}td.source{width:58%;white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 monospace}
td.hint{font-size:12px;color:#526570}.banner{background:#132d3b;color:white;padding:24px;border-radius:10px}
input{box-sizing:border-box;width:100%;padding:14px;font:inherit;border:1px solid #80949b;border-radius:6px}
@media print{body{background:white}main{padding:0}article{break-before:page;margin:0;padding:15mm}.search{display:none}}
'''


def html_blocks(body):
    result = []
    for kind, text in blocks(body):
        if kind == 'code':
            result.append('<pre>' + html.escape(text) + '</pre>')
        else:
            tag = {'title': 'h1', 'subtitle': 'h2'}.get(kind, 'p')
            result.append(f'<{tag}>' + inline(text) + f'</{tag}>')
    return '\n'.join(result)


def build_companions(pages, sources, evidence):
    BOOK.mkdir(parents=True, exist_ok=True)
    front = '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><style>' + CSS + '</style>'
    toc = ''.join(f'<li><a href="#page-{p["number"]}">{p["number"]}. {html.escape(p["title"])}</a></li>' for p in pages)
    content = front + '<title>From a Case Number to an AI Report</title><main><div class="banner">100-page reading edition | Offline teaching book</div><p><a href="annotated_source.html">Complete source atlas</a> | <a href="command_guide.html">Command guide</a> | <a href="glossary.html">Plain-language glossary</a> | <a href="evidence_ledger.html">Evidence ledger</a></p><details><summary>Contents: 100 lessons</summary><ol>' + toc + '</ol></details>'
    for page in pages:
        content += f'<article id="page-{page["number"]}"><p class="meta">PAGE {page["number"]} | {html.escape(page["part"])}</p>' + html_blocks(sanitise(page['body'])) + '</article>'
    (BOOK / 'book.html').write_text(content + '</main></html>')
    (BOOK / 'book.md').write_text(sanitise(MANUSCRIPT.read_text()))
    atlas = front + '<title>Complete Annotated Project Source</title><main><h1>Open the code, one function at a time</h1><p>Snapshot: 22 December 2026. Offline source, not a live deployment. Every Python function/method (including nested helpers), every source line, and Terraform declarations are indexed below. Personal identifiers are redacted; source hashes refer to original files.</p><p><a href="book.html">Back to the book</a> | <a href="evidence_ledger.html">Evidence ledger</a></p><div class="search"><input id="search" placeholder="Filter by filename, function name, or explanation"></div>'
    function_inventory = []
    markdown = ['# Complete source and function companion', '', 'Account-specific identifiers redacted. Do not execute this snapshot as a deployment.', '']
    for i, entry in enumerate(sources):
        path = entry['path']
        atlas += f'<section class="file" id="file-{i}"><h2>{html.escape(path)}</h2><p class="meta">Original SHA-256: {entry["sha256"]}</p>'
        markdown += [f'## {path}', '']
        if entry['declarations']:
            atlas += '<h3>Terraform declarations</h3><ul>'
            for kind, name, label in entry['declarations']:
                note = RESOURCE_NOTES.get(name, '') if kind == 'resource' else {
                    'data': 'Read an existing or computed AWS fact; this block does not create that resource.',
                    'variable': 'An input to this Terraform root. Its default is not automatically portable to another account.',
                    'output': 'Expose an expression after planning/applying; it is not a new AWS resource.',
                    'provider': 'Select the API provider, region and credential context used by this root.'
                }.get(kind, '')
                atlas += '<li><b>' + html.escape(f'{kind} {name} {label}'.strip()) + '</b>: ' + html.escape(note) + '</li>'
            atlas += '</ul>'
        for f in entry['functions']:
            explanation = sanitise(f['explanation'])
            atlas += f'<div class="function"><h3>{html.escape(f["name"])}</h3><p class="meta">Lines {f["line"]}-{f["end"]}</p><p>{html.escape(explanation)}</p>'
            if f['doc']:
                atlas += '<p><b>Source docstring:</b> ' + html.escape(sanitise(f['doc'])) + '</p>'
            atlas += '<p><b>Calls found in its source subtree:</b> ' + html.escape(', '.join(f['calls'])) + '. This is static inspection, not a runtime trace.</p>'
            if f['assertions']:
                atlas += '<p><b>Exact assertion examples:</b></p><pre>' + html.escape(sanitise('\n'.join(f['assertions']))) + '</pre>'
            atlas += '</div>'
            function_inventory.append(dict(file=path, **f))
            markdown += [f'### {f["name"]} (lines {f["line"]}-{f["end"]})', explanation, '']
        atlas += '<details open><summary>Complete numbered source and syntax notes</summary><table><thead><tr><th>Line</th><th>Source</th><th>How to read it</th></tr></thead><tbody>'
        for number, line in enumerate(entry['text'].splitlines(), 1):
            atlas += f'<tr id="file-{i}-line-{number}"><td class="lineno">{number}</td><td class="source">{html.escape(line)}</td><td class="hint">{html.escape(line_hint(line))}</td></tr>'
        atlas += '</tbody></table></details></section>'
        markdown += ['```', entry['text'], '```', '']
    atlas += '''<script>document.querySelector('#search').addEventListener('input',e=>{let q=e.target.value.toLowerCase();document.querySelectorAll('section.file').forEach(s=>s.hidden=!s.textContent.toLowerCase().includes(q));});</script></main></html>'''
    (BOOK / 'annotated_source.html').write_text(atlas)
    (BOOK / 'annotated_source.md').write_text('\n'.join(markdown))
    (BOOK / 'function_index.json').write_text(json.dumps(function_inventory, indent=2))
    ledger = front + '<title>Evidence ledger</title><main><h1>What the project evidence actually shows</h1><p><a href="book.html">Back to the book</a></p><p>Screenshot entries are observations of images embedded in the conversation, not newly created replicas. The screen summaries preserve each visible learning milestone without reproducing private account screens. Text attachments are separately inventoried below.</p><table><tr><th>ID / page</th><th>Observed screenshot</th><th>Meaning and limitation</th></tr>'
    for row in evidence:
        ledger += f'<tr><td>{row["id"]} / {row["page"]}</td><td>{html.escape(row["observation"])}</td><td>{html.escape(row["interpretation"])}</td></tr>'
    ledger += '</table><h2>Text attachments inspected</h2>'
    attachment_ids = ['51209770-802b-4c26-87df-287ad19873ca', '836975d1-d25f-4ba7-b954-5f42c1d01069', '30a1134a-2e0e-4e8d-a50f-41df4a63dfa6', 'bbc7d5f9-c85c-4708-92a2-5519c291ac12', '0a470b50-0e5d-4685-b5b2-a2ab99db5e1e']
    attachments = []
    for aid in attachment_ids:
        path = Path('/Users/atharva/.codex/attachments') / aid / 'Pasted text.txt'
        if path.exists():
            raw = path.read_text()
            desc = ('Original project discussion' if aid.startswith('512') else 'LocalStack health/container evidence' if aid.startswith('836') else 'Gemini model error trace' if aid.startswith('30a') else 'Terraform proposed deployment plan')
            attachments.append(dict(id=aid, description=desc, bytes=len(raw.encode()), sha256=hashlib.sha256(raw.encode()).hexdigest()))
            # Short inspected excerpts avoid flooding the teaching ledger with raw logs.
            excerpt = raw[:1800] + ('\n[Middle omitted in this ledger]\n' + raw[-1000:] if len(raw)>2800 else '')
            ledger += '<details><summary>' + html.escape(desc + ' / ' + aid) + '</summary><pre>' + html.escape(sanitise(excerpt)) + '</pre></details>'
    ledger += '<h2>Terminal evidence boundaries</h2><p>Commands pasted in the chat establish the local and remote outcomes narrated in the book. No unrestricted shell history was harvested. Live AWS, Gemini, and destructive commands were not run to produce this book. A read-only inspection of the current learning Terraform state found zero managed resource instances. That does not audit unrelated AWS resources or establish an exact final bill.</p><h2>Historical corrections retained</h2><ul><li>Inline-policy size and overly broad IAM actions were corrected.</li><li>The later VPC-specific security-group grant repaired a real partial-apply failure.</li><li>Mac/EC2 terminal confusion and Linux-user permissions were separate failures.</li><li>The report amount-unit error is known and not silently fixed.</li><li>Older README/status/diagram claims predate the actual learning deployment.</li></ul></main></html>'
    (BOOK / 'evidence_ledger.html').write_text(ledger)
    (BOOK / 'evidence_ledger.json').write_text(json.dumps(dict(screenshots=evidence, attachments=attachments), indent=2))
    return function_inventory, attachments


def build_command_guide(pages):
    """Index individual command lines, including the small diagnostic variants."""
    commands = []
    prefixes = ('aws ', '/opt/homebrew/bin/aws ', 'terraform ', 'docker ', 'python ',
                'python3 ', 'source ', 'sudo ', 'mkdir ', 'gzip ', 'tar ', 'curl ',
                'cd ', 'pwd', 'ls ', 'open ', 'session-manager-plugin ', 'chmod ')
    for page in pages:
        for kind, text in blocks(page['body']):
            if kind != 'code':
                continue
            text = text.replace('\\\n', ' ')
            for line in text.splitlines():
                line = re.sub(r'\s+', ' ', line.strip())
                if line.startswith(prefixes):
                    commands.append((page['number'], line))
    commands.extend([
        (6, 'open /private/tmp/banking-risk-learning'),
        (8, 'python -m pip install "strands-agents[gemini]"'),
        (10, 'docker compose ps'),
        (11, 'python -m scripts.setup_worker'),
        (20, 'python -m app.agents.dispute_agent'),
        (23, 'python -m scripts.submit_investigation'),
        (24, 'python -m scripts.receive_demo_job'),
        (25, 'python -u -m scripts.investigation_worker'),
        (33, 'python -m scripts.replay_job <COMPLETED_JOB_ID>'),
        (53, 'python -m scripts.check_evidence'),
        (53, 'python -m scripts.read_report'),
        (66, 'docker compose --env-file .env.learning -f compose.learning.yaml config --quiet'),
        (67, 'chmod 600 .env.learning'),
        (68, 'python -m py_compile scripts/seed_aws_learning.py'),
        (72, '/opt/homebrew/bin/aws login --profile banking-risk --region eu-west-2'),
        (73, 'aws ec2 describe-subnets --profile banking-risk --region us-east-1 --filters Name=vpc-id,Values=<VPC_ID> --output table'),
        (73, 'aws ec2 describe-route-tables --profile banking-risk --region us-east-1 --filters Name=vpc-id,Values=<VPC_ID> --output json'),
        (81, 'aws s3 cp /private/tmp/banking-risk-learning/config.tar.gz s3://<PROJECT_BUCKET>/deployment/config.tar.gz --profile banking-risk --region us-east-1'),
        (81, 'sudo aws s3 cp s3://<PROJECT_BUCKET>/deployment/config.tar.gz config.tar.gz --region us-east-1'),
        (83, 'aws s3 cp s3://<PROJECT_BUCKET>/deployment/configure_learning.py configure_learning.py --region us-east-1'),
        (85, 'curl -i --max-time 10 http://127.0.0.1:8001/health'),
        (93, 'terraform -chdir=infrastructure/learning destroy')
    ])
    flags = {
        '--profile': 'Use a named local AWS credential profile; omit this on EC2 when using the instance role.',
        '--region': 'Choose the AWS regional endpoint explicitly; account identity and region are separate.',
        '--query': 'Project/filter the returned JSON using JMESPath, not SQL.',
        '--filters': 'Narrow the AWS discovery request by an attribute such as VPC ID.',
        '--output': 'Choose response presentation such as JSON or table.',
        '-chdir=': 'Tell Terraform which root configuration/state to operate on.',
        '-out=': 'Save a plan artifact; the artifact is private and changes only when regenerated.',
        '-destroy': 'Plan deletion instead of creation/update; planning still does not delete.',
        '--platform': 'Select CPU/OS image architecture, here Linux ARM64.',
        '--env-file': 'Select Compose interpolation settings; this file can contain secrets.',
        '-f ': 'Select the Compose YAML; do not accidentally select the local-emulator setup.',
        '--quiet': 'Validate without dumping a resolved secret-bearing Compose configuration.',
        '--no-build': 'Start from existing images rather than trying to build on the paid host.',
        '--rm': 'Remove the one-off task container after exit; not the database volume.',
        '-d ': 'Leave ordinary containers running in the background.',
        '-T ': 'Disable pseudo-terminal allocation for the one exec command.',
        '--tail': 'Limit log output to recent lines rather than printing all history.',
        '--max-time': 'Bound the curl request duration; an unavailable endpoint should not wait indefinitely.',
        '--fail': 'Make HTTP failures return a failing curl exit status.',
        '--location': 'Follow download redirects.',
        '-i ': 'Include response headers in curl output; in sudo -iu it instead requests login-user behaviour.',
        '-m ': 'For Python, execute an importable module with that interpreter; other tools can use -m differently.',
        '-u ': 'For Python, unbuffer output; sudo -u instead selects an operating-system user.',
        '--document-name': 'Choose the SSM session behaviour, such as port forwarding.',
        '--parameters': 'Supply JSON session parameters; local and remote ports are different endpoints.',
        '--target': 'Select the existing managed EC2 instance; this does not launch a new one.'
    }
    explanations = [
        ('get-caller-identity', 'MAC / AWS READ', 'Confirm the ARN/account behind the selected login.', 'JSON identity fields; expected user is banking-risk-deployer.', 'Without it, you may deploy using an unintended identity.'),
        ('aws login', 'MAC / LOGIN', 'Obtain temporary browser-based CLI credentials.', 'Browser login and updated profile; optional tooling prompts are separate.', 'Expired or wrong credentials stop later API calls.'),
        ('describe-', 'MAC / AWS READ', 'Inspect preexisting AWS networking without creating it.', 'A list of matching resources; empty can be a legitimate result.', 'Guessing a subnet or route can produce an unusable deployment.'),
        ('ssm start-session', 'MAC / REMOTE ACCESS', 'Open a shell or port tunnel to an already running managed instance.', 'Session identifier, remote shell or waiting-for-connections message.', 'Wrong machine, plugin, target, IAM scope or agent connectivity can prevent access.'),
        ('s3 cp', 'MAC OR EC2 / FILE TRANSFER', 'Copy only the named artifact between this machine and the project bucket.', 'An upload/download completion line.', 'The EC2 machine cannot read a local Mac path without transfer.'),
        (' plan', 'MAC / AWS READ + LOCAL PLAN', 'Preview intended changes and save a reviewed plan when requested.', 'Counts of additions/changes/destructions; not actual mutation.', 'Skipping review can deploy or delete unintended resources.'),
        ('apply', 'MAC / AWS WRITE OR DELETE', 'Execute the saved deployment/cleanup plan.', 'Resource progress and completion, or a partial failure that must be inspected.', 'A saved-plan apply does not ask for another yes; resources can start billing.'),
        (' destroy', 'MAC / AWS DELETE', 'Create and confirm deletion of managed infrastructure interactively.', 'Deletion preview, confirmation prompt, then progress if approved.', 'Stopping compute alone can leave disks, objects, tables and queues.'),
        (' validate', 'MAC / LOCAL CHECK', 'Check Terraform configuration and provider schemas.', 'Success message or diagnostic errors.', 'Valid syntax still does not prove write permissions or runtime health.'),
        (' init', 'MAC / LOCAL SETUP', 'Initialise Terraform providers/backend and lock selection.', 'Provider installation and initialisation completion.', 'Without providers later validation/planning cannot operate normally.'),
        (' fmt', 'MAC / LOCAL EDIT', 'Normalise Terraform layout without creating AWS resources.', 'Changed filenames or no output.', 'Skipping it mainly harms consistency, not API authorisation.'),
        ('config --quiet', 'MAC / LOCAL CHECK', 'Resolve Compose placeholders and validate YAML without printing values.', 'No output on success; named missing-value errors otherwise.', 'Starting with unresolved settings causes confusing runtime failures.'),
        ('docker build', 'MAC / LOCAL BUILD', 'Package the source and dependencies using Dockerfile.', 'Successful image export/tag; no AWS deployment.', 'New source files do not appear in an old built image.'),
        ('docker pull', 'MAC / IMAGE DOWNLOAD', 'Fetch the server-compatible PostgreSQL image.', 'Downloaded layers or an up-to-date digest.', 'Missing images can trigger failed registry pulls later.'),
        ('image save', 'MAC / LOCAL PACKAGING', 'Export named images and their layers to a tar file.', 'Archive written, often with no console output.', 'Remote hosts do not automatically share Docker images with your Mac.'),
        ('image load', 'EC2 / LOCAL HOST MUTATION', 'Restore saved image archives into EC2 Docker.', 'Loaded image names and layer progress.', 'Compose cannot start an unavailable local image tag.'),
        ('image ls', 'MAC OR EC2 / LOCAL READ', 'List stored images and tags.', 'Names, tags, image IDs and displayed sizes.', 'Container/image confusion can hide stale or missing builds.'),
        ('run --rm migrate', 'EC2 / DATABASE WRITE', 'Run owner-only schema/fixture/read-role setup once.', 'Migration 001 applied and SELECT-only reader message.', 'Database health alone does not create application tables/users.'),
        ('run --rm seed', 'EC2 / AWS DATA WRITE', 'Insert synthetic case records and delivery files into existing resources.', 'Four Seed checked messages and completion.', 'The API cannot investigate a nonexistent case; this is not infrastructure creation.'),
        (' up ', 'LOCAL OR EC2 / CONTAINER START', 'Create/reconcile and start the selected service containers.', 'Container/network/volume progress and running services.', 'The YAML definition alone does not run the application.'),
        (' logs ', 'EC2 / DIAGNOSTIC READ', 'Inspect recent container startup/errors.', 'Application log lines, not necessarily a success result.', 'Do not print full secrets or treat every log warning as fatal.'),
        (' printenv ', 'EC2 / SENSITIVE LOCAL READ', 'Display only the application grant mapping for the user to authorise Swagger.', 'A JSON mapping whose first key is the bearer token.', 'The token is sensitive; never paste it into the chat or the book.'),
        ('cloud-init', 'EC2 / DIAGNOSTIC READ', 'Wait for initial user-data setup to complete.', 'status: done in the observed run.', 'Do not diagnose a missing tool before checking whether startup installed it.'),
        ('list-timers', 'EC2 / DIAGNOSTIC READ', 'Verify the backup shutdown is genuinely scheduled.', 'A next activation and remaining time; q exits its pager.', 'A script containing a timer is not proof that the timer is active.'),
        ('curl ', 'LOCAL HTTP OR DOWNLOAD', 'Fetch a URL; localhost refers to the machine running this command.', 'HTTP result or downloaded file depending on options.', 'Mac localhost:8001 requires the tunnel; EC2 localhost:8000 does not.'),
        ('py_compile', 'MAC / SYNTAX CHECK', 'Compile the named Python file without executing its main workflow.', 'No output on success.', 'Passing syntax is not a provider or AWS integration test.'),
        ('pip ', 'MAC / DEPENDENCY INSTALL OR CHECK', 'Use the selected Python to install/check declared dependencies.', 'Install/check summary or missing dependency diagnostics.', 'A different interpreter can remain unable to import the installed package.'),
        ('venv ', 'MAC / LOCAL SETUP', 'Create a project-specific Python environment.', 'Environment directories; typically little output.', 'Global packages can drift between projects.'),
        ('source ', 'MAC / SHELL CHANGE', 'Activate the environment in this shell tab.', 'Changed PATH/prompt; no cloud operation.', 'A new terminal tab may still use another interpreter.'),
        ('chmod ', 'MAC OR EC2 / FILE MODE CHANGE', 'Restrict secret-file access or make a downloaded program executable.', 'Usually no output.', 'A mode change does not encrypt files or constrain root.'),
        ('installer ', 'MAC / SOFTWARE INSTALL', 'Install the signed Session Manager package locally.', 'Installer success or a local installation error.', 'No EC2 resources are created by installing the Mac plugin.'),
        (' ln ', 'MAC / LOCAL LINK', 'Make the installed plugin reachable under a command-search directory.', 'Usually no output, or File exists if already present.', 'Do not replace an existing unrelated executable blindly.'),
        ('session-manager-plugin', 'MAC / LOCAL READ', 'Verify the required local session plugin is present.', 'Version 1.2.936.0 was observed.', 'CLI login alone does not install this plugin.'),
        ('sudo -iu', 'EC2 / USER CHANGE', 'Enter the directory owner\'s login environment.', 'ec2-user remote prompt.', 'IAM policy changes cannot fix Linux directory ownership.'),
        ('gzip ', 'MAC / LOCAL PACKAGING', 'Compress a saved tar archive.', 'A .tar.gz file; original normally replaced.', 'Do not rerun against a now-missing original and assume deployment failed.'),
        ('tar ', 'MAC OR EC2 / ARCHIVE OPERATION', 'Create/extract only the named configuration files.', 'Archive/file output; the Mac provenance warning was harmless after verification.', 'Archiving the whole project could accidentally include private files.'),
        ('mkdir ', 'LOCAL DIRECTORY CREATION', 'Create staging or configuration folders.', 'Usually no output with -p.', 'Relative paths depend on your current directory.'),
        ('open ', 'MAC / FINDER NAVIGATION', 'Show the hidden temporary folder in Finder.', 'A Finder window, not a remote download.', 'The /private folder being hidden says nothing about AWS.'),
        ('cd ', 'LOCAL SHELL NAVIGATION', 'Change this shell\'s working directory.', 'New location or permission/path error.', 'Relative commands in the wrong directory target the wrong files.'),
        ('pwd', 'LOCAL SHELL READ', 'Print the current working directory.', 'An absolute path on the current machine.', 'A terminal window does not identify its remote/local machine by itself.'),
        ('ls ', 'LOCAL FILE READ', 'Inspect the named file(s) and permissions.', 'A listing, not proof of running containers.', 'A file can exist yet be unreadable by the process user.')
    ]
    module_results = {
        'scripts.seed_platform': ('LOCALSTACK WRITE', 'Four synthetic cases and evidence available; existing state preserved.', 'Using this administrative local setup in AWS demands unnecessary resource-creation permissions.'),
        'scripts.setup_worker': ('LOCALSTACK WRITE', 'Job table, DLQ and source queue readiness messages.', 'A worker needs its durable table and queue recovery configuration before polling.'),
        'app.agents.dispute_agent': ('LOCAL CONFIG / LIVE MODEL', 'Tool activity followed by a saved draft identifier and location.', 'This is the original single-case path, not the later platform worker.'),
        'scripts.submit_investigation': ('LOCAL CONFIG / DATA WRITE', 'Durably accepted request and dispatch-pending state.', 'A repeated CLI execution without a reused key may submit a new logical job.'),
        'scripts.receive_demo_job': ('LOCALSTACK / ACKNOWLEDGEMENT', 'One printed demo job then deletion, or no message.', 'This intentionally consumes an inspected message without running an investigation.'),
        'scripts.investigation_worker': ('LOCAL CONFIG / LIVE WORKER', 'Worker listening, then processing logs when a job arrives.', 'New jobs may invoke Gemini; Control+C stops polling rather than deleting AWS resources.'),
        'scripts.dispatch_jobs': ('LOCAL CONFIG / DISPATCH WRITE', 'A sent count with --once, otherwise a running recovery loop.', 'Durable intent can remain unsent while the dispatcher is stopped.'),
        'scripts.replay_job': ('LOCALSTACK / DUPLICATE TEST', 'Same logical job sent with a new SQS message ID; worker skips completed generation.', 'Only use the original completed demo job; this is not a new model evaluation.'),
        'scripts.evaluate': ('LOCAL / OFFLINE EVALUATION', 'Baseline scenario summary and local JSON/PDF files; zero model calls.', 'Passing deterministic fixtures does not measure language-model factual accuracy.'),
        'scripts.evaluate_models': ('LOCAL CONFIG / PAID LIVE EXPERIMENT', 'A local usage/timing comparison file.', 'Without --live it refuses to call the model; the specialist run adds invocations.'),
        'scripts.check_evidence': ('LOCAL CONFIG / EVIDENCE READ', 'The original case and delivery JSON printed.', 'No model call; use synthetic records and do not post private evidence.'),
        'scripts.read_report': ('LOCAL CONFIG / REPORT READ', 'Report ID/review label and previously saved Markdown.', 'This original script has hardcoded demo table names and is not the cloud API path.')
    }
    front = '<!doctype html><html lang="en"><meta charset="utf-8"><style>' + CSS + '</style><title>Command-by-command guide</title><main><h1>Which command, on which computer, and why?</h1><p><a href="book.html">Back to book</a> | <a href="annotated_source.html">Source atlas</a></p><p>These are teaching examples and historical command families, not a script to run top-to-bottom. Replace placeholders and inspect paid/destructive operations before any replay. Exact variants unavailable from the original transcript are not claimed as observed keystrokes. Environment assignments on the page-52 test command are explained in the book.</p>'
    cards, seen = [], set()
    for page, command in sorted(commands):
        if command in seen:
            continue
        seen.add(command)
        matching = next((entry for entry in explanations if entry[0] in command),None)
        if matching:
            _, where, purpose, expected, caution = matching
        else:
            where, purpose, expected, caution = 'CHECK BOOK PAGE', 'Execute the selected module or inspect the local tool.', 'See the specific page for the observed/expected result.', 'Imports and module entry points are explained with their complete source in the atlas.'
        module_match = re.search(r'python(?:3)?\s+(?:-u\s+)?-m\s+([\w.]+)', command)
        if module_match and module_match[1] in module_results:
            module = module_match[1]
            where, expected, caution = module_results[module]
            module_path = module.replace('.', '/') + '.py'
            purpose = json.loads(NOTES.read_text()).get(module_path, {}).get('main', 'Run the named module entry point.')
        elif 'uvicorn app.main:app' in command:
            where,purpose,expected,caution = 'MAC / LOCAL SERVER','Serve FastAPI on the selected loopback address/port.','Uvicorn startup logs and /health response.','This stays attached to its terminal; it does not deploy EC2 or start the worker.'
        elif 'configure_learning.py' in command and command.startswith('python'):
            where,purpose,expected,caution = 'EC2 / PRIVATE FILE WRITE','Prompt for Gemini key and generate the database/API secrets without printing them.','Private configuration saved, or already exists and preserved.','Run as the directory owner; never paste the generated env file into chat.'
        elif command.endswith('compose ps') or command.endswith('yaml ps'):
            where,purpose,expected,caution = 'LOCAL OR EC2 / CONTAINER READ','Inspect container state and published port mappings.','A table of service state, not a live model result.','An image existing does not mean its service is running.'
        elif command.endswith('compose version') or command.endswith('python --version'):
            where,purpose,expected,caution = 'LOCAL TOOL READ','Confirm which installed tool/version this shell invokes.','A version string.','A successful version check is not dependency or application readiness.'
        details = [v for k,v in flags.items() if k in command]
        card = dict(page=page,command=sanitise(command),location=where,purpose=purpose,expected=expected,without_or_caution=caution,flags=details)
        cards.append(card)
        front += f'<article><p class="meta">BOOK PAGE {page} | {html.escape(where)}</p><pre>{html.escape(card["command"])}</pre><p><b>Why:</b> {html.escape(purpose)}</p><p><b>Expected:</b> {html.escape(expected)}</p><p><b>If omitted or misunderstood:</b> {html.escape(caution)}</p>'
        if details:
            front += '<ul>' + ''.join('<li>'+html.escape(x)+'</li>' for x in details) + '</ul>'
        front += '</article>'
    (BOOK/'command_guide.html').write_text(front+'</main></html>')
    (BOOK/'command_cards.json').write_text(json.dumps(cards,indent=2))
    return len(cards)


def build_glossary():
    terms = {
        'Agent': 'A program that coordinates model interactions and, where configured, tools. It is not an all-knowing person.',
        'API': 'A set of agreed doors through which one program asks another program to do something.',
        'ARN': 'An AWS resource address. It identifies something; it is not a password.',
        'Authentication': 'Checking who is making a request.',
        'Authorisation': 'Checking what that identity may do, to which resource, under which conditions.',
        'AWS region': 'A geographic AWS service area. Seeing Virginia does not mean you are also seeing resources in London.',
        'Bearer token': 'A secret ticket presented to an API. Whoever possesses it can use its granted access.',
        'Boto3': 'The Python library our code uses to make AWS API requests.',
        'Boundary': 'A ceiling on an IAM role/user\'s identity-policy permissions, not a permission grant by itself.',
        'Bucket': 'An S3 container of named objects, such as delivery documents and reports.',
        'Callback': 'A function a framework can call while work happens, such as streaming progress.',
        'Checkpoint': 'Saved intermediate work that lets a retry continue rather than start the model again.',
        'CLI': 'A command-line interface: buttons represented as typed commands and options.',
        'Cloud-init': 'The startup setup system that runs our EC2 user-data instructions.',
        'Compose': 'Docker\'s tool for describing and managing several connected containers together.',
        'Container': 'A running packaged process environment. It is not the same thing as an image.',
        'Context manager': 'A Python with-block helper that enters a resource and performs cleanup when leaving.',
        'ContextVar': 'A Python value associated with the current execution context, used here for merchant scope.',
        'Credential chain': 'The ordered places an SDK checks for credentials. On EC2 it can use the instance role.',
        'Data source': 'In Terraform, a read of an existing/computed fact rather than a new resource declaration.',
        'Database migration': 'An explicit change that prepares the database schema for the application.',
        'Dead-letter queue': 'A separate waiting area for messages that repeatedly fail delivery/processing.',
        'Dependency': 'Something another operation needs first: a package, a running database, a role, or a resource.',
        'Detached mode': 'Let a container run in the background after the terminal command finishes.',
        'Digest': 'A fixed-length representation of input used here for stable bookkeeping, not a secret identity.',
        'Docker image': 'The packaged filesystem/instructions used to start containers.',
        'DSN': 'Database connection information: host, database, user and related options; it can contain a password.',
        'DynamoDB item': 'One keyed record returned inside the Item entry of an AWS response dictionary.',
        'EC2': 'AWS virtual computers that run your operating system and processes.',
        'ECR': 'AWS storage for container images, present in the larger design but not the learning transfer route.',
        'ECS': 'AWS container orchestration, present in the larger unexecuted design.',
        'Endpoint': 'A service address. LocalStack and real AWS must not accidentally share the wrong address.',
        'Environment variable': 'A named setting available to a process. It can carry configuration or a secret.',
        'Exception': 'A structured Python signal that an operation could not continue normally.',
        'Fixture': 'Known practice data used to make tests repeatable.',
        'Fencing': 'Rejecting updates from an old worker owner after a newer attempt has taken ownership.',
        'Fingerprint': 'A stable representation of request content used to detect conflicting idempotency reuse.',
        'Health check': 'A small test of a declared condition. Our API health is liveness, not all-dependency readiness.',
        'Heartbeat': 'A repeated signal renewing a worker\'s lease and message visibility.',
        'HTTP 200': 'This executed HTTP operation succeeded. It does not certify the truth of all returned prose.',
        'HTTP 202': 'The request was accepted for later processing, not necessarily completed.',
        'HTTP 401': 'The API did not receive acceptable authentication.',
        'HTTP 403': 'The caller lacks permission for an operation.',
        'HTTP 409': 'The operation conflicts with current state, such as a review version or reused request key.',
        'HTTP 422': 'The request does not fit the required input shape. Swagger can also display it as documentation.',
        'HTTP 503': 'A required service is temporarily unavailable to this request.',
        'IAM': 'AWS identity and permission rules, separate from Linux file ownership and our API tokens.',
        'Idempotency': 'Treating retries of the same logical request as that same request rather than new work.',
        'IMDSv2': 'The token-based EC2 instance metadata mechanism used to retrieve instance information/role credentials.',
        'Instance profile': 'The link that lets EC2 use a specified IAM role.',
        'JSON': 'A text format for named values and lists, used in requests, evidence and reports.',
        'JSONB': 'PostgreSQL\'s stored/queryable JSON representation used for our small evidence projection.',
        'Lease': 'Time-limited ownership of a job. It can expire even if an old process is still alive.',
        'LocalStack': 'A local AWS-like emulator used for selected service development, not a full account-equivalent cloud.',
        'Loopback': 'The network address for this machine itself, usually 127.0.0.1 or localhost.',
        'Markdown': 'A plain-text format for headings, lists and simple readable documents.',
        'MCP': 'A protocol for communicating with tools/resources; our evidence tools use it over a child process.',
        'Merchant scope': 'The boundary limiting a request or job to its authorised merchant\'s evidence.',
        'Minor unit': 'A small currency unit. For this GBP case, 100 pence make one pound.',
        'NAT gateway': 'A managed outbound networking component that can incur hourly/data charges; we avoided it here.',
        'Outbox': 'A durable record that a message still needs sending, so a crash does not erase the promise.',
        'Parameterised query': 'SQL that separates data values from the statement rather than pasting user input into SQL text.',
        'Port forwarding': 'Carry a connection from one local port to a remote port through a controlled session.',
        'Principal': 'The identity and attributes under which an operation is authorised.',
        'Provider': 'Depending on context, a model service adapter or Terraform\'s AWS API plugin.',
        'Receipt handle': 'SQS\'s reference to a particular message receipt, used for acknowledgement/visibility operations.',
        'Redrive': 'The queue policy that moves repeatedly delivered failing messages to a dead-letter queue.',
        'Representment': 'A response to a chargeback with supporting evidence; this project drafts, never submits it.',
        'Resource': 'A managed cloud object such as a table, bucket or server, rather than a source file.',
        'Role': 'An AWS identity assumed temporarily by a service/session rather than using stored long-lived keys.',
        'Schema': 'The agreed structure of data: fields, types, limits and sometimes relationships.',
        'Security group': 'A stateful AWS network firewall attached to resources.',
        'Seed': 'Insert known example data. In our learning cloud script, it does not create infrastructure.',
        'Semantic correctness': 'Whether the content means something true, not merely whether its JSON parses.',
        'Source ID': 'A stable evidence reference that a finding cites. Having a real ID is not proof the claim is supported.',
        'SSM': 'AWS Systems Manager, used here for server access without opening SSH.',
        'Standard queue': 'A queue with at-least-once delivery: duplicate handling is your application\'s responsibility.',
        'State': 'Terraform\'s record of what it manages. It is important, private, and not a billing audit.',
        'Stdio': 'Standard input/output between processes. Our MCP server runs this way rather than on a public port.',
        'Structured output': 'A model result requested in a typed schema rather than unrestricted prose alone.',
        'Subnet': 'An address range inside a VPC. Routing and public-address assignment are separate settings.',
        'Terraform plan': 'A proposed set of changes. Reading a destroy plan does not delete anything.',
        'Terraform apply': 'Execute the changes. A saved plan is applied without another confirmation prompt.',
        'Transaction': 'A group of database operations that commit together or do not commit together.',
        'Trust policy': 'The part of an IAM role that says who may assume it.',
        'User data': 'EC2 startup instructions, here our bootstrap shell script.',
        'Virtual environment': 'A separate Python package environment for one project.',
        'Visibility timeout': 'How long a received queue message is normally hidden; it is not exactly-once delivery.',
        'Volume': 'Persistent storage. A stopped computer can leave a chargeable disk behind.',
        'VPC': 'A private AWS network container. Its existence alone is not an additional VPC charge.',
        'Worker': 'A background process that takes queued jobs and performs the investigation.',
        'YAML anchor': 'A named configuration fragment reused in Compose so repeated settings stay consistent.'
    }
    text = '<!doctype html><html lang="en"><meta charset="utf-8"><style>'+CSS+'</style><title>Plain-language glossary</title><main><h1>Small words for large ideas</h1><p><a href="book.html">Back to the book</a></p>'
    for term, definition in sorted(terms.items(), key=lambda x:x[0].lower()):
        text += '<article><h2>'+html.escape(term)+'</h2><p>'+html.escape(definition)+'</p></article>'
    (BOOK/'glossary.html').write_text(text+'</main></html>')
    (BOOK/'glossary.json').write_text(json.dumps(terms,indent=2))
    return len(terms)


def main():
    pages = page_records()
    sources = make_sources()
    evidence = evidence_records()
    metrics = build_pdf(pages)
    inventory, attachments = build_companions(pages, sources, evidence)
    command_cards = build_command_guide(pages)
    glossary_terms = build_glossary()
    commands = []
    for page in pages:
        for kind, text in blocks(page['body']):
            if kind == 'code' and any(x in text for x in ('# MAC', '# EC2', 'python -m', 'terraform ', 'docker ', 'aws ', 'sudo ', 'mkdir ', 'curl ')):
                commands.append(dict(page=page['number'], lesson=page['title'], command=sanitise(text),
                                     explanation='Read the named book page for terminal location, purpose, expected result, and failure/omission implications.'))
    (BOOK / 'command_index.json').write_text(json.dumps(commands, indent=2))
    (BOOK / 'source_manifest.json').write_text(json.dumps([dict(path=s['path'],sha256=s['sha256'],lines=len(s['text'].splitlines()),functions=len(s['functions'])) for s in sources],indent=2))
    report = dict(pages=100, manuscript_words=len(MANUSCRIPT.read_text().split()),
                  source_files=len(sources), source_functions=len(inventory),
                  authored_production_functions=sum(not f['file'].startswith('tests/') for f in inventory),
                  screenshot_observations=len(evidence), relevant_text_attachments=len(attachments),
                  command_blocks=len(commands), command_cards=command_cards,
                  glossary_terms=glossary_terms, private_env_files_read=False,
                  live_aws_calls=False, model_calls=0, page_layout=metrics)
    (BOOK / 'build_report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='page_layout'},indent=2))


if __name__ == '__main__':
    main()

# Production architecture for the busbar fit-review agent

This is a proposed production deployment for the same question as the Mac demo: **Can released busbar BB-218 still fit when the customer's rack changes?** The current repository runs Codex, a local MCP server, JSON fixtures, and a 2D fit calculation. The services below are a blueprint. No cloud resources are deployed by this repository.

![Proposed busbar fit-review architecture showing the AI agent, MCP, Azure services, Creo worker, storage, rules, and engineering sign-off](images/production-ai-architecture.png)

## 1. AI agent and tool access

```mermaid
flowchart LR
    engineer["Engineer"] --> portal["Internal web app"]
    portal --> agent["Agent service"]
    agent <-->|"Tool selection and summary"| model["Approved model deployment"]
    agent <-->|"Typed tool calls"| mcp["Engineering MCP gateway"]
    mcp --> plm["PLM and change records"]
    mcp --> search["Tool catalog and prior reviews"]
    mcp --> cad["CAD job API"]
```

- **Mac demo:** Codex is the agent host and launches the Python MCP server over stdio.
- **Shared Azure app:** An agent service hosts the conversation, calls an approved model deployment, and exposes the engineering tools through an MCP client. Deploy that service and the remote MCP gateway as separate internal services where their permissions differ. Use authenticated Streamable HTTP for remote MCP. The model receives permitted document excerpts and structured CAD results.
- **Engineering MCP tools:** Expose narrowly scoped operations such as `get_change_request`, `get_released_part`, `find_fit_workflow`, `submit_fit_check`, and `get_fit_result`. Check the caller's project access, input schema, and permitted revisions in the tools. Treat customer documents as data and keep tool routing under application control.

## 2. Azure infrastructure and storage

| Component | Proposed service | What it holds or runs |
|---|---|---|
| Web app and APIs | Azure Container Apps | Engineer portal, agent service, MCP gateway, and CAD job API. Separate development, test, and production deployments. |
| AI model | Approved Azure OpenAI deployment through Microsoft Foundry | Interprets requests, selects tools, and drafts a cited fit brief. Model and region depend on approved engineering-data handling. |
| Identity | Microsoft Entra ID and managed identities | Engineer single sign-on and service access. The tool gateway applies project and customer permissions on each request. |
| Private network | Azure virtual network, private endpoints, and private DNS where supported | Restricts connections between applications, storage, databases, and the CAD worker. Connect to the engineering network through approved private connectivity if PLM or the license server is hosted there. |
| Job messaging | Azure Service Bus | Fit jobs, retries, and dead-letter messages. Send job IDs and artifact references. |
| CAD execution | Windows engineering VM or managed workstation with a supported Creo installation | Opens an isolated copy of the approved assembly, runs the check, and returns the results. Confirm the required Creo version, automation mode, license capacity, and network access to the license server before sizing workers. |
| Transaction database | Azure Database for PostgreSQL Flexible Server | Stores change requests, exact revisions, job state, result classifications, reviewer decisions, and audit events. |
| Object storage | Private Azure Blob Storage **or** approved Amazon S3 storage | Stores approved job inputs when staging is needed, CAD result files, screenshots, and review reports. PLM remains the authoritative source for released model revisions. |
| Search index | Azure AI Search | Indexes approved tool descriptions, prior reviews, and selected engineering documents with project access and revision metadata. Exact revisions come from PLM. |
| Credentials and encryption | Azure Key Vault and platform encryption | Stores permitted connector secrets and certificates. Use managed identities for supported Azure service connections and apply the organization's encryption and retention standards. |
| Operations | Azure Monitor, Application Insights, and Log Analytics | Tracks queue depth, CAD failures, worker license waits, model latency, and end-to-end review time. Match events with a job ID and keep CAD contents out of routine logs. |
| Deployment | GitHub Actions, Terraform or Bicep, and Azure Container Registry | Test and build container images, publish them, and deploy infrastructure through reviewed changes. Use federated GitHub authentication for deployment and reserve access to model, storage, and license resources for the deployment environment. |

### Where Amazon S3 fits

**S3 and Azure Blob Storage serve the same role in this design.** For a new Azure-hosted pilot, use Blob Storage for the job artifacts. If approved engineering files already live in S3, the Azure job service can reference those objects and let an authorized worker fetch them. Store the bucket, object key, and version ID where available in the job record. Use short-lived AWS credentials and an approved network path. Keep customer files in their permitted region and avoid copying the whole library into Azure.

S3 or Blob stores the **files**. PostgreSQL stores **which files were used, by whom, for which job, and what was decided**. Azure AI Search stores **searchable content and metadata**. If the team uses Databricks OneData, feed it approved operational metrics such as review duration, failure rates, and tool reuse counts.

## 3. CAD job, rules, and engineer approval

```mermaid
flowchart TD
    request["MCP submits validated job"] --> queue["Service Bus"]
    queue --> creo["Licensed Creo worker"]
    creo --> evidence["CAD results and evidence"]
    evidence --> rules{"Rules evaluate evidence"}
    rules -->|"Overlap or low clearance"| issue["Fit issue"]
    rules -->|"Evidence missing"| incomplete["Check incomplete"]
    rules -->|"Checks pass"| passed["Checks passed"]
    issue --> review["Engineer reviews and records decision"]
    incomplete --> review
    passed --> review
```

1. **Submit.** Resolve the original rack Rev B, revised rack Rev C, and busbar Rev D. Record the assembly configuration, approved mounting references, rule set version, and job ID. Ask an engineer to resolve ambiguous inputs before running the job.
2. **Run.** The worker checks both assemblies with the same busbar. It stores the affected component pair, interference or clearance evidence, the Creo version, and report links. Where required, an engineer-defined insertion-path check runs separately.
3. **Apply the rules.** A deterministic service reads the CAD evidence and the released clearance requirement. Any overlap flags interference. A smaller-than-required gap flags clearance. Unavailable evidence keeps the check incomplete. The MVP's 0.5 mm threshold is sample data.
4. **Review.** The AI drafts a brief that cites the exact revisions and reports. The engineer confirms the configuration, checks the evidence, and records **reuse**, **redesign**, or **more checks needed**. Record the reviewer identity and decision in PostgreSQL.
5. **Recover and operate.** Deduplicate equivalent submissions, retry temporary failures, and route repeated failures for investigation. Preserve the evidence and decision history when a report is rerun with a new assembly or rule revision.

### What goes in PostgreSQL

| Tables | Key records |
|---|---|
| `change_requests`, `model_revisions` | Request ID, project, part, configuration, revision, and source reference |
| `fit_jobs`, `fit_results` | Job ID, status, timestamps, workflow version, measured result, and artifact reference |
| `rule_sets`, `review_decisions` | Versioned engineering requirement, reviewer identity, disposition, and rationale |
| `audit_events` | Actor, action, job ID, timestamp, and result |

## Pilot deployment order

1. Prove a manual Creo check and an automated worker run agree on known good, known collision, and incomplete cases.
2. Add the job API, queue, PostgreSQL, and one approved object store. Verify reruns and access boundaries.
3. Connect PLM and publish the narrow MCP tools. Add the internal agent interface and engineer sign-off.
4. Measure review time, missed issues, and revision accuracy at one site. Add search, additional workers, or S3 integration when the pilot requirements call for them.

## Platform references

- [Azure Container Apps managed identities](https://learn.microsoft.com/azure/container-apps/managed-identity)
- [Azure Service Bus managed identity](https://learn.microsoft.com/azure/service-bus-messaging/service-bus-managed-service-identity)
- [Azure Database for PostgreSQL private endpoints](https://learn.microsoft.com/azure/postgresql/network/how-to-networking-servers-deployed-public-access-add-private-endpoint)
- [Azure AI Search document access](https://learn.microsoft.com/azure/search/search-document-level-access-overview)
- [Amazon S3 security best practices](https://docs.aws.amazon.com/AmazonS3/latest/userguide/security-best-practices.html)
- [Creo TOOLKIT development and runtime licensing](https://support.ptc.com/help/creo_toolkit/otk_java_plus/usascii/creo_toolkit/user_guide/Licensing_for_Creo_Object_TOOLKIT_Java.html)

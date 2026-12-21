import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { z } from "zod";

export interface DeploymentRecord {
  service: string;
  version: string;
  environment: "staging" | "production";
  replicas: number;
  canaryErrorRatePct: number;
  criticalCves: number;
  testPassRatePct: number;
  status: "healthy" | "degraded";
  owner: string;
}

const ACTIVE_DEPLOYMENTS: DeploymentRecord[] = [
  {
    service: "payments-api",
    version: "v2.14.0",
    environment: "production",
    replicas: 6,
    canaryErrorRatePct: 0.12,
    criticalCves: 0,
    testPassRatePct: 99.8,
    status: "healthy",
    owner: "checkout-sre",
  },
  {
    service: "payments-api",
    version: "v2.15.0-rc1",
    environment: "staging",
    replicas: 2,
    canaryErrorRatePct: 0.18,
    criticalCves: 0,
    testPassRatePct: 99.7,
    status: "healthy",
    owner: "checkout-sre",
  },
  {
    service: "auth-gateway",
    version: "v4.3.2-rc2",
    environment: "staging",
    replicas: 2,
    canaryErrorRatePct: 1.45,
    criticalCves: 1,
    testPassRatePct: 98.4,
    status: "degraded",
    owner: "identity-platform",
  },
  {
    service: "search-indexer",
    version: "v1.9.4",
    environment: "production",
    replicas: 4,
    canaryErrorRatePct: 0.08,
    criticalCves: 0,
    testPassRatePct: 99.9,
    status: "healthy",
    owner: "discovery-eng",
  },
];

const PRODUCTION_POLICY = [
  "# Production Release Gate Policy (v2.1)",
  "- Minimum unit + integration test pass rate: 99.5%",
  "- Maximum allowed critical CVEs: 0",
  "- Maximum canary 5xx error rate: 0.50%",
  "- Minimum staging replica soak: 2 replicas healthy",
  "- Verdict: READY only when all four gates pass; otherwise BLOCKED.",
].join("\n");

export function createReleaseGateServer(): McpServer {
  const server = new McpServer({
    name: "release-gate-server",
    version: "1.0.0",
  });

  server.registerTool(
    "list_active_deployments",
    {
      title: "List Active Deployments",
      description: "List active service deployments across staging and production.",
      inputSchema: {
        environment: z
          .enum(["all", "staging", "production"])
          .default("all")
          .describe("Filter deployments by target environment"),
      },
    },
    async ({ environment }) => {
      const matches =
        environment === "all"
          ? ACTIVE_DEPLOYMENTS
          : ACTIVE_DEPLOYMENTS.filter((d) => d.environment === environment);

      return {
        content: [
          {
            type: "text",
            text: JSON.stringify(
              {
                environment,
                count: matches.length,
                deployments: matches,
              },
              null,
              2
            ),
          },
        ],
      };
    }
  );

  server.registerTool(
    "check_release_readiness",
    {
      title: "Check Release Readiness",
      description: "Evaluate a release candidate against production deployment gates.",
      inputSchema: {
        service: z.string().min(1).describe("Service name, e.g. payments-api"),
        version: z.string().min(1).describe("Release version, e.g. v2.15.0-rc1"),
        target_env: z
          .enum(["staging", "production"])
          .default("production")
          .describe("Target deployment environment"),
      },
    },
    async ({ service, version, target_env }) => {
      const record = ACTIVE_DEPLOYMENTS.find(
        (d) => d.service === service && d.version === version
      );

      if (!record) {
        return {
          isError: true,
          content: [
            {
              type: "text",
              text: JSON.stringify({
                error: "RELEASE_NOT_FOUND",
                message: `No active build found for ${service} ${version}`,
              }),
            },
          ],
        };
      }

      const failingGates: string[] = [];
      if (record.testPassRatePct < 99.5) {
        failingGates.push(`test_pass_rate=${record.testPassRatePct}% (< 99.5%)`);
      }
      if (record.criticalCves > 0) {
        failingGates.push(`critical_cves=${record.criticalCves} (> 0)`);
      }
      if (record.canaryErrorRatePct > 0.5) {
        failingGates.push(`canary_error_rate=${record.canaryErrorRatePct}% (> 0.50%)`);
      }

      const verdict = failingGates.length === 0 ? "READY" : "BLOCKED";
      const result = {
        service: record.service,
        version: record.version,
        target_env,
        verdict,
        gates_passed: 3 - failingGates.length,
        gates_total: 3,
        failing_gates: failingGates,
        owner: record.owner,
        recommendation:
          verdict === "READY"
            ? `Promote ${record.service} ${record.version} to ${target_env}.`
            : `Hold promotion of ${record.service} ${record.version} until all failing gates clear.`,
      };

      return {
        content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
      };
    }
  );

  server.registerResource(
    "production-release-policy",
    "release://policy/production",
    {
      title: "Production Release Gate Policy",
      description: "Mandatory quality and security thresholds for production promotion.",
      mimeType: "text/markdown",
    },
    async (uri) => ({
      contents: [
        {
          uri: uri.href,
          mimeType: "text/markdown",
          text: PRODUCTION_POLICY,
        },
      ],
    })
  );

  return server;
}

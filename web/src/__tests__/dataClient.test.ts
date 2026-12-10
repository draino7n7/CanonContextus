import { describe, expect, it } from "vitest";
import { createDataClient, DataClientError } from "../data/client";
import { createFixtureMap, createMockFetch } from "../test/mockFixtures";

describe("StaticDataClient & canonical node routing", () => {
  it("deduplicates concurrent requests and caches responses in memory", async () => {
    const calls: string[] = [];
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap(), calls),
    });

    const [first, second] = await Promise.all([
      client.getCatalog(),
      client.getCatalog(),
    ]);
    const third = await client.getCatalog();

    expect(first.stats.node_count).toBe(43580);
    expect(second).toBe(first);
    expect(third).toBe(first);
    expect(calls).toEqual(["/data/catalog.json"]);
  });

  it("resolves book_shard canonical IDs (verse, chapter, and prologue)", async () => {
    const calls: string[] = [];
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap(), calls),
    });

    const verseRoute = await client.resolveNodeRoute("douay-rheims:John.6.54");
    expect(verseRoute).toEqual({
      work: "douay-rheims",
      chunkId: "John.6",
      focusNodeId: "douay-rheims:John.6.54",
    });

    const chapterRoute = await client.resolveNodeRoute("douay-rheims:John.6");
    expect(chapterRoute).toEqual({
      work: "douay-rheims",
      chunkId: "John.6",
      focusNodeId: "douay-rheims:John.6",
    });

    const prologueRoute = await client.resolveNodeRoute("douay-rheims:Sir.P.1");
    expect(prologueRoute).toEqual({
      work: "douay-rheims",
      chunkId: "Sir.P",
      focusNodeId: "douay-rheims:Sir.P.1",
    });

    // Cached routes.json and routes/douay-rheims.json are not refetched.
    expect(calls).toEqual([
      "/data/routes.json",
      "/data/routes/douay-rheims.json",
      "/data/routes/douay-rheims/John.json",
      "/data/routes/douay-rheims/Sir.json",
    ]);
  });

  it("resolves work_map canonical IDs across Baltimore, Trent, and CCC", async () => {
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap()),
    });

    await expect(
      client.resolveNodeRoute("baltimore-catechism:L23.Q905"),
    ).resolves.toEqual({
      work: "baltimore-catechism",
      chunkId: "L23",
      focusNodeId: "baltimore-catechism:L23.Q905",
    });

    await expect(
      client.resolveNodeRoute("baltimore-catechism:P.1"),
    ).resolves.toEqual({
      work: "baltimore-catechism",
      chunkId: "P",
      focusNodeId: "baltimore-catechism:P.1",
    });

    await expect(
      client.resolveNodeRoute("catechism-of-trent:2.4.25"),
    ).resolves.toEqual({
      work: "catechism-of-trent",
      chunkId: "2.4",
      focusNodeId: "catechism-of-trent:2.4.25",
    });

    await expect(client.resolveNodeRoute("catechism-ccc:1384")).resolves.toEqual(
      {
        work: "catechism-ccc",
        chunkId: "1382-1401",
        focusNodeId: "catechism-ccc:1384",
      },
    );
  });

  it("loads chunks and lazy links separately with independent caching", async () => {
    const calls: string[] = [];
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(createFixtureMap(), calls),
    });

    const chunk = await client.getChunk("douay-rheims", "John.6");
    expect(chunk.node_count).toBe(1);
    expect(calls).toEqual(["/data/chunks/douay-rheims/John.6.json"]);

    const links = await client.getChunkLinks("douay-rheims", "John.6");
    expect(links.backlinks["douay-rheims:John.6.54"][0].source).toBe(
      "catechism-ccc:1384",
    );
    expect(calls).toEqual([
      "/data/chunks/douay-rheims/John.6.json",
      "/data/links/douay-rheims/John.6.json",
    ]);

    await client.getChunkLinks("douay-rheims", "John.6");
    expect(calls).toHaveLength(2);
  });

  it("raises typed errors for invalid IDs, unknown works, missing nodes, and HTTP/network failures", async () => {
    const fixtures = createFixtureMap();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures),
    });

    await expect(client.resolveNodeRoute("invalid-id")).rejects.toMatchObject({
      name: "DataClientError",
      code: "INVALID_NODE_ID",
    });

    await expect(
      client.resolveNodeRoute("unknown-work:1.1"),
    ).rejects.toMatchObject({
      code: "UNKNOWN_WORK",
    });

    await expect(
      client.resolveNodeRoute("douay-rheims:John.99.99"),
    ).rejects.toMatchObject({
      code: "UNKNOWN_NODE",
    });

    await expect(
      client.resolveNodeRoute("catechism-ccc:99999"),
    ).rejects.toMatchObject({
      code: "UNKNOWN_NODE",
    });

    await expect(client.getChunk("douay-rheims", "Missing.1")).rejects.toBeInstanceOf(
      DataClientError,
    );

    const networkFailureClient = createDataClient({
      baseUrl: "/data/",
      fetchFn: async () => {
        throw new Error("Offline");
      },
    });
    await expect(networkFailureClient.getCatalog()).rejects.toMatchObject({
      code: "NETWORK_ERROR",
    });
  });

  it("does not cache transient HTTP failures and succeeds on retry", async () => {
    let attempts = 0;
    const fixtures = createFixtureMap();
    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: async (input) => {
        attempts += 1;
        if (attempts === 1) {
          return new Response("Unavailable", {
            status: 503,
            statusText: "Service Unavailable",
          });
        }
        return createMockFetch(fixtures)(input);
      },
    });

    await expect(client.getCatalog()).rejects.toMatchObject({
      code: "HTTP_ERROR",
      status: 503,
    });
    const catalog = await client.getCatalog();
    expect(catalog.stats.work_count).toBe(4);
    expect(attempts).toBe(2);
  });

  it("enforces REQ-ARCH-03 by rejecting external_copyrighted chunks containing prose fields", async () => {
    const fixtures = createFixtureMap();
    const poisoned = structuredClone(
      fixtures["/data/chunks/catechism-ccc/1382-1401.json"],
    ) as Record<string, unknown>;
    const nodes = poisoned.nodes as Array<Record<string, unknown>>;
    nodes[0].text = "Leaked copyrighted prose";
    fixtures["/data/chunks/catechism-ccc/1382-1401.json"] = poisoned;

    const client = createDataClient({
      baseUrl: "/data/",
      fetchFn: createMockFetch(fixtures),
    });

    await expect(
      client.getChunk("catechism-ccc", "1382-1401"),
    ).rejects.toMatchObject({
      code: "COPYRIGHT_VIOLATION",
    });
  });
});

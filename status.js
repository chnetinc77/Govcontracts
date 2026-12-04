// Vercel serverless function: forwards a status change to the Contabo API.
export default async function handler(req, res) {
  if (req.method !== "POST") {
    return res.status(405).json({ error: "POST only" });
  }
  const { ocid, status } = req.body || {};
  if (!ocid || !status) {
    return res.status(400).json({ error: "ocid and status required" });
  }
  try {
    const r = await fetch(
      `${process.env.BID_API_URL}/notices/${encodeURIComponent(ocid)}/status`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-api-key": process.env.BID_API_KEY,
        },
        body: JSON.stringify({ status }),
      }
    );
    const body = await r.json();
    res.status(r.status).json(body);
  } catch (err) {
    res.status(502).json({ error: "Could not reach the bid server" });
  }
}

export default async function handler(req, res) {
  try {
    const r = await fetch(`${process.env.BID_API_URL}/notices`, {
      headers: { "x-api-key": process.env.BID_API_KEY },
    });
    const body = await r.json();
    res.status(r.status).json(body);
  } catch (err) {
    res.status(502).json({ error: "Could not reach the bid server" });
  }
}

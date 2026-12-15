import { NextResponse } from "next/server";
import { buildModelTop100Evaluation } from "@/lib/modelEvaluation";

export const dynamic = "force-dynamic";

export async function GET() {
  const body = buildModelTop100Evaluation();
  return NextResponse.json(body, {
    headers: {
      "Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400",
    },
  });
}
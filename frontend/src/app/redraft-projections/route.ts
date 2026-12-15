import { NextResponse } from "next/server";
import {
  buildRedraftBoard,
  parseRedraftModel,
  type RedraftBoardResponse,
} from "@/lib/redraftProjections";

export const dynamic = "force-dynamic";

function wantsHtml(request: Request): boolean {
  const accept = request.headers.get("accept") ?? "";
  return accept.includes("text/html") && !accept.includes("application/json");
}

export async function GET(request: Request) {
  if (wantsHtml(request)) {
    return NextResponse.redirect(new URL("/redraft-projections/board", request.url));
  }

  const { searchParams } = new URL(request.url);
  const model = parseRedraftModel(searchParams.get("model"));

  const body: RedraftBoardResponse = buildRedraftBoard(model);
  return NextResponse.json(body, {
    headers: {
      "Cache-Control": "public, s-maxage=3600, stale-while-revalidate=86400",
    },
  });
}
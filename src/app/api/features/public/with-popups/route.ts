import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  return NextResponse.json({
    status: 'success',
    data: [],
    total: 0,
    page: 1,
    limit: 1000
  });
}

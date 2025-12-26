import { NextRequest, NextResponse } from 'next/server';
import { MetaConnectionModel } from '@lib/db/models/MetaConnection';
import { connectDB } from '@lib/db/client';

export async function POST(request: NextRequest) {
  try {
    await connectDB();
    
    const tenantId = request.headers.get('x-tenant-id') || 'default';
    const body = await request.json();
    
    const { selectedPageIds, selectedBusinessAccountId, selectedAdsAccountId } = body;
    
    const connection = await MetaConnectionModel.findOneAndUpdate(
      { tenantId, status: 'ACTIVE' },
      {
        selectedPageIds,
        selectedBusinessAccountId,
        selectedAdsAccountId,
      },
      { new: true }
    );
    
    if (!connection) {
      return NextResponse.json(
        { error: 'No active Meta connection found' },
        { status: 404 }
      );
    }
    
    return NextResponse.json({
      success: true,
      message: 'Selections updated successfully',
      data: {
        selectedPageIds: connection.selectedPageIds,
        selectedBusinessAccountId: connection.selectedBusinessAccountId,
        selectedAdsAccountId: connection.selectedAdsAccountId,
      }
    });
  } catch (error) {
    console.error('Update selections error:', error);
    return NextResponse.json(
      { error: 'Failed to update selections' },
      { status: 500 }
    );
  }
}

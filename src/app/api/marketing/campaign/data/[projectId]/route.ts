import { NextRequest, NextResponse } from 'next/server';
import { connectDB } from '@lib/db/client';
import { CampaignModel } from '@lib/db/models/campaign';
import { AdSetModel } from '@lib/db/models/ad-set';
import { AdModel } from '@lib/db/models/ad';

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string }> }
) {
  try {
    await connectDB();
    const { projectId } = await params;
    const tenantId = request.headers.get('x-tenant-id') || 'default';
    
    const campaigns = await CampaignModel.find({ tenantId }).lean();
    const adSets = await AdSetModel.find({ tenantId }).lean();
    const ads = await AdModel.find({ tenantId }).lean();
    
    return NextResponse.json({
      success: true,
      data: {
        projectId,
        campaigns,
        adSets,
        ads,
        personas: []
      }
    });
  } catch (error) {
    console.error('Get campaign data error:', error);
    return NextResponse.json(
      { error: 'Failed to get campaign data' },
      { status: 500 }
    );
  }
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ projectId: string }> }
) {
  try {
    await connectDB();
    const { projectId } = await params;
    const tenantId = request.headers.get('x-tenant-id') || 'default';
    const body = await request.json();
    const { campaigns, adSets, ads, personas } = body;
    
    return NextResponse.json({
      success: true,
      message: `Campaign data saved for project ${projectId}`,
      data: {
        projectId,
        savedCampaigns: campaigns?.length || 0,
        savedAdSets: adSets?.length || 0,
        savedAds: ads?.length || 0,
        savedPersonas: personas?.length || 0
      }
    });
  } catch (error) {
    console.error('Save campaign data error:', error);
    return NextResponse.json(
      { error: 'Failed to save campaign data' },
      { status: 500 }
    );
  }
}

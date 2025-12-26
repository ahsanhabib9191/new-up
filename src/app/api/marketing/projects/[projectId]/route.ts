import { NextRequest, NextResponse } from 'next/server';

interface RouteParams {
  params: Promise<{ projectId: string }>;
}

export async function GET(
  request: NextRequest,
  { params }: RouteParams
) {
  try {
    const { projectId } = await params;

    const mockProject = {
      _id: projectId,
      url: 'https://example.com/product',
      analysis_id: `analysis_${projectId}`,
      product: {
        title: 'Sample Product',
        brand: 'Example Brand',
        category: 'General',
        description: 'A sample product for demonstration',
      },
      platforms: ['facebook', 'instagram'],
      createdAt: new Date().toISOString(),
      status: 'completed',
    };

    return NextResponse.json({
      success: true,
      data: mockProject,
    });
  } catch (error) {
    console.error('Get project error:', error);
    return NextResponse.json(
      { success: false, message: 'Failed to get project' },
      { status: 500 }
    );
  }
}

export async function DELETE(
  request: NextRequest,
  { params }: RouteParams
) {
  try {
    const { projectId } = await params;

    return NextResponse.json({
      success: true,
      message: `Project ${projectId} deleted`,
    });
  } catch (error) {
    console.error('Delete project error:', error);
    return NextResponse.json(
      { success: false, message: 'Failed to delete project' },
      { status: 500 }
    );
  }
}

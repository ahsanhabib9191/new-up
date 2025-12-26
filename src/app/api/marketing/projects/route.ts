import { NextRequest, NextResponse } from 'next/server';

const mockProjects: any[] = [];

export async function GET(request: NextRequest) {
  try {
    return NextResponse.json({
      success: true,
      data: mockProjects,
    });
  } catch (error) {
    console.error('Get projects error:', error);
    return NextResponse.json(
      { success: false, message: 'Failed to get projects' },
      { status: 500 }
    );
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    
    const newProject = {
      _id: `proj_${Date.now()}`,
      ...body,
      createdAt: new Date().toISOString(),
    };
    
    mockProjects.push(newProject);
    
    return NextResponse.json({
      success: true,
      data: newProject,
    });
  } catch (error) {
    console.error('Create project error:', error);
    return NextResponse.json(
      { success: false, message: 'Failed to create project' },
      { status: 500 }
    );
  }
}

import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  try {
    const commonCities = [
      { key: 'dhaka', name: 'Dhaka', country: 'BD', type: 'city', radius: 25 },
      { key: 'chittagong', name: 'Chittagong', country: 'BD', type: 'city', radius: 25 },
      { key: 'sylhet', name: 'Sylhet', country: 'BD', type: 'city', radius: 25 },
      { key: 'rajshahi', name: 'Rajshahi', country: 'BD', type: 'city', radius: 25 },
      { key: 'khulna', name: 'Khulna', country: 'BD', type: 'city', radius: 25 },
      { key: 'comilla', name: 'Comilla', country: 'BD', type: 'city', radius: 25 },
      { key: 'gazipur', name: 'Gazipur', country: 'BD', type: 'city', radius: 25 },
      { key: 'narayanganj', name: 'Narayanganj', country: 'BD', type: 'city', radius: 25 },
    ];
    
    return NextResponse.json({
      success: true,
      data: commonCities
    });
  } catch (error) {
    console.error('Get common cities error:', error);
    return NextResponse.json(
      { error: 'Failed to get common cities' },
      { status: 500 }
    );
  }
}

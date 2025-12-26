import { NextRequest, NextResponse } from 'next/server';

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams;
    const query = searchParams.get('q') || '';
    const country = searchParams.get('country') || 'BD';
    
    const cities = [
      { key: 'dhaka', name: 'Dhaka', country: 'BD', type: 'city' },
      { key: 'chittagong', name: 'Chittagong', country: 'BD', type: 'city' },
      { key: 'sylhet', name: 'Sylhet', country: 'BD', type: 'city' },
      { key: 'rajshahi', name: 'Rajshahi', country: 'BD', type: 'city' },
      { key: 'khulna', name: 'Khulna', country: 'BD', type: 'city' },
    ].filter(city => 
      city.name.toLowerCase().includes(query.toLowerCase()) && 
      city.country === country
    );
    
    return NextResponse.json({
      success: true,
      data: cities
    });
  } catch (error) {
    console.error('Search cities error:', error);
    return NextResponse.json(
      { error: 'Failed to search cities' },
      { status: 500 }
    );
  }
}

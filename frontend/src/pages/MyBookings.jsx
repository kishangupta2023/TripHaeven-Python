import React, { useEffect, useState } from 'react'
import Title from '../components/Title'
import { assets } from '../assets/assets'
import { useAppContext } from '../context/AppContext'
import toast from 'react-hot-toast'

const MyBookings = () => {

    const { axios, getToken, user } = useAppContext();
    const [bookings, setBookings] = useState([]);
    const [loading, setLoading] = useState(true);

    const fetchUserBookings = async () => {
        try {
            setLoading(true);
            const token = await getToken();
            const { data } = await axios.get('/api/bookings/user', { headers: { Authorization: `Bearer ${token}` } });
            if (data.success) {
                setBookings(data.bookings || []);
            }
            else {
                toast.error(data.message);
            }
        } catch (error) {
            toast.error(error.message);
        } finally {
            setLoading(false);
        }
    };

    const handlePayment = async (bookingId) => {
        try {
            const token = await getToken();
            const { data } = await axios.post('/api/bookings/stripe-payment', { bookingId }, { headers: { Authorization: `Bearer ${token}` } });
            if (data.success) {
                window.location.href = data.url;
            } else {
                toast.error(data.message);
            }
        } catch (error) {
            toast.error(error.message);
        }
    };

    useEffect(() => {
        if (user) {
            fetchUserBookings();
        } else {
            setLoading(false);
        }
    }, [user]);

    return (
        <div className='py-28 md:pb-35 md:pt-32 px-4 md:px-16 lg:px-24 xl:px-32'>
            <Title title='My Bookings' subTitle='Easily manage your past, current, and upcoming hotel reservations in one place. Plan your trips seamlessly with just a few clicks' align='left' />
            <div className="max-w-6xl mt-8 w-full text-gray-800">
                <div className="hidden md:grid md:grid-cols-[3fr_2fr_1fr] w-full border-b border-gray-300 font-medium text-base py-3">
                    <div className="w-1/3">Hotels</div>
                    <div className="w-1/3">Date & Timings</div>
                    <div className="w-1/3">Payment</div>
                </div>

                {loading ? (
                    <div className="flex justify-center items-center py-20">
                        <div className="animate-spin rounded-full h-12 w-12 border-4 border-gray-300 border-t-primary"></div>
                    </div>
                ) : bookings.length === 0 ? (
                    <div className="text-center py-16 text-gray-500">
                        <p className="text-lg font-medium">No bookings found</p>
                        <p className="text-sm mt-1">Explore our hotels and make your first booking today!</p>
                    </div>
                ) : (
                    bookings.map((booking) => (
                        <div key={booking._id} className="grid grid-cols-1 md:grid-cols-[3fr_2fr_1fr] w-full border-b border-gray-300 py-6 first:border-t">
                            <div className="flex flex-col md:flex-row">
                                <img 
                                    className="min-md:w-44 h-32 rounded shadow object-cover" 
                                    src={booking.room?.images?.[0] || "/placeholder.jpg"} 
                                    alt="hotel-img" 
                                />
                                <div className="flex flex-col gap-1.5 max-md:mt-3 min-md:ml-4">
                                    <p className="font-playfair text-2xl">
                                        {booking.hotel?.name || "Hotel Reservation"}
                                        {booking.room?.roomType && (
                                            <span className="font-inter text-sm"> ({booking.room.roomType})</span>
                                        )}
                                    </p>
                                    <div className="flex items-center gap-1 text-sm text-gray-500">
                                        <img src={assets.locationIcon} alt="location-icon" />
                                        <span>{booking.hotel?.address || "Address unavailable"}</span>
                                    </div>
                                    <div className="flex items-center gap-1 text-sm text-gray-500">
                                        <img src={assets.guestsIcon} alt="guests-icon" />
                                        <span>Guests: {booking.guests}</span>
                                    </div>
                                    <p className="text-base font-medium">Total: ${booking.totalPrice}</p>
                                </div>
                            </div>

                            <div className="flex flex-row md:items-center md:gap-12 mt-3 gap-8">
                                <div>
                                    <p className="font-medium text-sm">Check-In:</p>
                                    <p className="text-gray-500 text-sm">{booking.checkInDate ? new Date(booking.checkInDate).toDateString() : "N/A"}</p>
                                </div>
                                <div>
                                    <p className="font-medium text-sm">Check-Out:</p>
                                    <p className="text-gray-500 text-sm">{booking.checkOutDate ? new Date(booking.checkOutDate).toDateString() : "N/A"}</p>
                                </div>
                            </div>

                            <div className="flex flex-col items-start justify-center pt-3">
                                <div className="flex items-center gap-2">
                                    <div className={`h-3 w-3 rounded-full ${booking.isPaid ? "bg-green-500" : "bg-red-500"}`}></div>
                                    <p className={`text-sm font-medium ${booking.isPaid ? "text-green-500" : "text-red-500"}`}>
                                        {booking.isPaid ? "Paid" : "Unpaid"}
                                    </p>
                                </div>
                                {!booking.isPaid && (
                                    <button onClick={()=> handlePayment(booking._id)} className="px-4 py-1.5 mt-4 text-xs border border-gray-400 rounded-full hover:bg-gray-50 transition-all cursor-pointer">
                                        Pay Now
                                    </button>
                                )}
                            </div>
                        </div>
                    ))
                )}
            </div>
        </div>
    );
};

export default MyBookings;
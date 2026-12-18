ALTER POLICY "Anyone can submit a booking" ON public.bookings WITH CHECK (
 status = 'new' AND admin_note IS NULL
 AND char_length(btrim(name)) BETWEEN 1 AND 200
 AND char_length(btrim(phone)) BETWEEN 1 AND 64
 AND char_length(vehicle_category) BETWEEN 1 AND 100
 AND (plate_number IS NULL OR char_length(plate_number) <= 100)
 AND (desired_time IS NULL OR char_length(desired_time) <= 100)
 AND (comment IS NULL OR char_length(comment) <= 10000)
);
ALTER POLICY "Anyone can submit a request" ON public.requests WITH CHECK (
 status = 'new' AND admin_note IS NULL
 AND char_length(btrim(name)) BETWEEN 1 AND 200
 AND char_length(btrim(phone)) BETWEEN 1 AND 64
 AND char_length(source_form) BETWEEN 1 AND 100
 AND (vehicle_category IS NULL OR char_length(vehicle_category) <= 100)
 AND (plate_number IS NULL OR char_length(plate_number) <= 100)
 AND (desired_time IS NULL OR char_length(desired_time) <= 100)
 AND (comment IS NULL OR char_length(comment) <= 10000)
);
ALTER POLICY "Anyone can read active seo_locations" ON public.seo_locations USING (is_active = true);
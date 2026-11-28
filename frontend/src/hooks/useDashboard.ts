import { useState, useEffect } from "react";

export interface Doctor {
  id: number;
  name: string;
  specialty: string;
}

export interface Appointment {
  id: number;
  doctor: string;
  specialty: string;
  date: string;
  time: string;
  status: string;
}

interface Stats {
  total: number;
  booked: number;
  cancelled: number;
}

async function request(url: string) {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response.json();
}

export function useDashboard() {
  const [doctors, setDoctors] = useState<Doctor[]>([]);
  const [appointments, setAppointments] =
    useState<Appointment[]>([]);

  const [stats, setStats] = useState<Stats>({
    total: 0,
    booked: 0,
    cancelled: 0,
  });

  const [online, setOnline] = useState(false);
  const [doctor, setDoctor] = useState("1");

  const [date, setDate] = useState(() => {
    const day = new Date();
    day.setDate(day.getDate() + 1);

    while (day.getDay() === 0 || day.getDay() === 6) {
      day.setDate(day.getDate() + 1);
    }

    return day.toLocaleDateString("en-CA");
  });

  const [slots, setSlots] = useState<string[]>([]);
  const [availabilityError, setAvailabilityError] = useState("");

  useEffect(() => {
    let active = true;

    async function refresh() {
      try {
        const [d, a, s] = await Promise.all([
          request("/api/doctors"),
          request("/api/appointments"),
          request("/api/dashboard"),
        ]);

        if (!active) return;

        setDoctors(d.doctors ?? []);
        setAppointments(a.appointments ?? []);
        setStats(s.appointments);
        setOnline(true);
      } catch {
        if (active) setOnline(false);
      }
    }

    void refresh();
    const timer = window.setInterval(refresh, 2000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    let active = true;

    async function refreshSlots() {
      try {
        const params = new URLSearchParams({ doctor, date });
        const result = await request(`/api/availability?${params}`);

        if (!active) return;

        setSlots(result.available_slots ?? []);
        setAvailabilityError(
          result.success ? "" : result.error ?? "No availability"
        );
      } catch {
        if (active) {
          setSlots([]);
          setAvailabilityError("Unable to load availability");
        }
      }
    }

    void refreshSlots();
    const timer = window.setInterval(refreshSlots, 2000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [doctor, date]);

  return {
    doctors,
    appointments,
    stats,
    online,
    doctor,
    setDoctor,
    date,
    setDate,
    slots,
    availabilityError,
  };
}

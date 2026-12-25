import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Toaster } from "react-hot-toast";
import { useAuthStore } from "@/store/authStore.ts";
import DashboardLayout from "@/layouts/DashboardLayout.tsx";
import LoginPage from "@/pages/LoginPage.tsx";
import DashboardPage from "@/pages/DashboardPage.tsx";
import CourseFilesListPage from "@/pages/CourseFilesListPage.tsx";
import NewCourseFilePage from "@/pages/NewCourseFilePage.tsx";
import CourseFileStudioPage from "@/pages/CourseFileStudioPage.tsx";
import AdminUsersPage from "@/pages/AdminUsersPage.tsx";
import AdminTemplatesPage from "@/pages/AdminTemplatesPage.tsx";
import AdminCalendarPage from "@/pages/AdminCalendarPage.tsx";
import AdminSettingsPage from "@/pages/AdminSettingsPage.tsx";
import HodQueuePage from "@/pages/HodQueuePage.tsx";
import UploadsPage from "@/pages/UploadsPage.tsx";

function ProtectedRoute({ children, roles }: { children: JSX.Element; roles?: string[] }) {
  const { user, initialized } = useAuthStore();
  if (!initialized) return <div className="p-12 text-center text-sm text-slate-500">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    const home = user.role === "admin" ? "/admin" : user.role === "hod" ? "/hod" : "/faculty";
    return <Navigate to={home} replace />;
  }
  return children;
}

function HomeRedirect() {
  const { user, initialized } = useAuthStore();
  if (!initialized) return null;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === "admin") return <Navigate to="/admin" replace />;
  if (user.role === "hod") return <Navigate to="/hod" replace />;
  return <Navigate to="/faculty" replace />;
}

export default function App() {
  const hydrate = useAuthStore((s) => s.hydrate);
  useEffect(() => {
    hydrate();
  }, [hydrate]);

  return (
    <BrowserRouter>
      <Toaster position="top-right" />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<HomeRedirect />} />

        <Route
          element={
            <ProtectedRoute>
              <DashboardLayout />
            </ProtectedRoute>
          }
        >
          <Route path="/admin" element={<ProtectedRoute roles={["admin"]}><DashboardPage /></ProtectedRoute>} />
          <Route path="/admin/users" element={<ProtectedRoute roles={["admin"]}><AdminUsersPage /></ProtectedRoute>} />
          <Route path="/admin/templates" element={<ProtectedRoute roles={["admin"]}><AdminTemplatesPage /></ProtectedRoute>} />
          <Route path="/admin/calendar" element={<ProtectedRoute roles={["admin"]}><AdminCalendarPage /></ProtectedRoute>} />
          <Route path="/admin/settings" element={<ProtectedRoute roles={["admin", "hod"]}><AdminSettingsPage /></ProtectedRoute>} />

          <Route path="/faculty" element={<ProtectedRoute roles={["faculty", "admin"]}><DashboardPage /></ProtectedRoute>} />
          <Route path="/uploads" element={<UploadsPage />} />

          <Route path="/hod" element={<ProtectedRoute roles={["hod", "admin"]}><DashboardPage /></ProtectedRoute>} />
          <Route path="/hod/queue" element={<ProtectedRoute roles={["hod", "admin"]}><HodQueuePage /></ProtectedRoute>} />

          <Route path="/course-files" element={<CourseFilesListPage />} />
          <Route path="/course-files/new" element={<NewCourseFilePage />} />
          <Route path="/course-files/:id" element={<CourseFileStudioPage />} />
        </Route>

        <Route path="*" element={<HomeRedirect />} />
      </Routes>
    </BrowserRouter>
  );
}

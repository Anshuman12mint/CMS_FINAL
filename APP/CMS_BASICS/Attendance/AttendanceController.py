from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Attendance.AttendanceDTO import AttendanceDTO, AttendanceWriteRequest
from APP.CMS_BASICS.Attendance.AttendanceRepository import AttendanceRepository
from APP.CMS_BASICS.Attendance.AttendanceService import AttendanceService
from APP.Utils.Api.Pagination import PageResponse, paginateItems
from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository

router = APIRouter(prefix="/api/attendance", tags=["attendance"], dependencies=[Depends(getCurrentUser)])


def getAttendanceService(session: Session = Depends(getDbSession)) -> AttendanceService:
    return AttendanceService(session, AttendanceRepository(session), StudentRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[AttendanceDTO])
def getAttendance(
    studentId: int | None = Query(default=None),
    statusValue: str | None = Query(default=None, alias="status"),
    sortDir: str = Query(default="desc"),
    currentUser=Depends(getCurrentUser),
    attendanceService: AttendanceService = Depends(getAttendanceService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[AttendanceDTO]:
    items = resolveAttendanceList(studentId, statusValue, sortDir, currentUser, attendanceService, authorizationService)
    return items


@router.get("/page", response_model=PageResponse[AttendanceDTO])
def getAttendancePage(
    studentId: int | None = Query(default=None),
    statusValue: str | None = Query(default=None, alias="status"),
    sortDir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=100),
    currentUser=Depends(getCurrentUser),
    attendanceService: AttendanceService = Depends(getAttendanceService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> PageResponse[AttendanceDTO]:
    return paginateItems(
        resolveAttendanceList(studentId, statusValue, sortDir, currentUser, attendanceService, authorizationService),
        page,
        pageSize,
    )


@router.get("/{attendanceId}", response_model=AttendanceDTO)
def getAttendanceById(
    attendanceId: int,
    currentUser=Depends(getCurrentUser),
    attendanceService: AttendanceService = Depends(getAttendanceService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> AttendanceDTO:
    attendance = attendanceService.findAttendance(attendanceId)
    student = attendanceService.findStudent(attendance.studentId)
    authorizationService.ensureStudentAccess(currentUser, student)
    return attendanceService.toDto(attendance)


@router.post("", response_model=AttendanceDTO, status_code=status.HTTP_201_CREATED)
def createAttendance(
    request: AttendanceWriteRequest,
    currentUser=Depends(getCurrentUser),
    attendanceService: AttendanceService = Depends(getAttendanceService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> AttendanceDTO:
    student = attendanceService.findStudent(request.studentId)
    authorizationService.ensureAttendanceMutationAccess(currentUser, student)
    return attendanceService.createAttendance(request)


@router.put("/{attendanceId}", response_model=AttendanceDTO)
def updateAttendance(
    attendanceId: int,
    request: AttendanceWriteRequest,
    currentUser=Depends(getCurrentUser),
    attendanceService: AttendanceService = Depends(getAttendanceService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> AttendanceDTO:
    student = attendanceService.findStudent(request.studentId)
    authorizationService.ensureAttendanceMutationAccess(currentUser, student)
    return attendanceService.updateAttendance(attendanceId, request)


@router.delete("/{attendanceId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteAttendance(
    attendanceId: int,
    currentUser=Depends(getCurrentUser),
    attendanceService: AttendanceService = Depends(getAttendanceService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    attendance = attendanceService.findAttendance(attendanceId)
    student = attendanceService.findStudent(attendance.studentId)
    authorizationService.ensureAttendanceMutationAccess(currentUser, student)
    attendanceService.deleteAttendance(attendanceId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def resolveAttendanceList(
    studentId: int | None,
    statusValue: str | None,
    sortDir: str,
    currentUser,
    attendanceService: AttendanceService,
    authorizationService: AuthorizationService,
) -> list[AttendanceDTO]:
    if authorizationService.isAdminOrStaff(currentUser):
        return attendanceService.getAttendance(studentId, statusValue=statusValue, sortDir=sortDir)
    if authorizationService.isStudent(currentUser):
        currentStudent = authorizationService.requireCurrentStudent(currentUser)
        if studentId is not None and studentId != currentStudent.studentId:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Students can only view their own attendance")
        return attendanceService.getAttendance(currentStudent.studentId, statusValue=statusValue, sortDir=sortDir)
    if authorizationService.isTeacher(currentUser):
        if studentId is not None:
            student = attendanceService.findStudent(studentId)
            authorizationService.ensureStudentAccess(currentUser, student)
            return attendanceService.getAttendance(student.studentId, statusValue=statusValue, sortDir=sortDir)
        items = attendanceService.getAttendance(None, statusValue=statusValue, sortDir=sortDir)
        return [
            item
            for item in items
            if item.studentId is not None and authorizationService.canAccessCourse(currentUser, attendanceService.findStudent(item.studentId).courseCode)
        ]
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")

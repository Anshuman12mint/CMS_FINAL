from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.CMS_BASICS.Course.CourseRepository import CourseRepository
from APP.Utils.Api.Pagination import PageResponse, paginateItems
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService
from APP.CMS_BASICS.Student.StudentDTO import StudentDTO, StudentWriteRequest
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Student.StudentService import StudentService

router = APIRouter(prefix="/api/students", tags=["students"], dependencies=[Depends(getCurrentUser)])


def getStudentService(session: Session = Depends(getDbSession)) -> StudentService:
    return StudentService(session, StudentRepository(session), CourseRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[StudentDTO])
def getStudents(
    courseCode: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sortBy: str | None = Query(default=None),
    sortDir: str = Query(default="desc"),
    currentUser=Depends(getCurrentUser),
    studentService: StudentService = Depends(getStudentService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[StudentDTO]:
    students = studentService.getAllStudents(courseCode, search=search, sortBy=sortBy, sortDir=sortDir)
    return filterStudentList(currentUser, students, authorizationService)


@router.get("/page", response_model=PageResponse[StudentDTO])
def getStudentsPage(
    courseCode: str | None = Query(default=None),
    search: str | None = Query(default=None),
    sortBy: str | None = Query(default=None),
    sortDir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=100),
    currentUser=Depends(getCurrentUser),
    studentService: StudentService = Depends(getStudentService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> PageResponse[StudentDTO]:
    students = studentService.getAllStudents(courseCode, search=search, sortBy=sortBy, sortDir=sortDir)
    return paginateItems(filterStudentList(currentUser, students, authorizationService), page, pageSize)


@router.get("/{studentId}", response_model=StudentDTO)
def getStudent(
    studentId: int,
    currentUser=Depends(getCurrentUser),
    studentService: StudentService = Depends(getStudentService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StudentDTO:
    student = studentService.findStudent(studentId)
    authorizationService.ensureStudentAccess(currentUser, student)
    return studentService.toDto(student)


@router.post("", response_model=StudentDTO, status_code=status.HTTP_201_CREATED)
def createStudent(
    request: StudentWriteRequest,
    currentUser=Depends(getCurrentUser),
    studentService: StudentService = Depends(getStudentService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StudentDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can create students")
    return studentService.createStudent(request)


@router.put("/{studentId}", response_model=StudentDTO)
def updateStudent(
    studentId: int,
    request: StudentWriteRequest,
    currentUser=Depends(getCurrentUser),
    studentService: StudentService = Depends(getStudentService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> StudentDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can update students")
    return studentService.updateStudent(studentId, request)


@router.delete("/{studentId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteStudent(
    studentId: int,
    currentUser=Depends(getCurrentUser),
    studentService: StudentService = Depends(getStudentService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can delete students")
    studentService.deleteStudent(studentId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def filterStudentList(currentUser, students: list[StudentDTO], authorizationService: AuthorizationService) -> list[StudentDTO]:
    if authorizationService.isAdminOrStaff(currentUser):
        return students
    if authorizationService.isTeacher(currentUser):
        return [student for student in students if authorizationService.canAccessCourse(currentUser, student.courseCode)]
    if authorizationService.isStudent(currentUser):
        currentStudent = authorizationService.requireCurrentStudent(currentUser)
        return [student for student in students if student.studentId == currentStudent.studentId]
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")

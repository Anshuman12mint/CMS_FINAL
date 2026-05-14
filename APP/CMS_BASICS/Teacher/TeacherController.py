from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.CMS_BASICS.Course.CourseRepository import CourseRepository
from APP.Utils.Api.Pagination import PageResponse, paginateItems
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.CMS_BASICS.Subject.SubjectRepository import SubjectRepository
from APP.CMS_BASICS.Teacher.TeacherCourseRepository import TeacherCourseRepository
from APP.CMS_BASICS.Teacher.TeacherDTO import TeacherDTO, TeacherWriteRequest
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.Teacher.TeacherService import TeacherService
from APP.CMS_BASICS.Teacher.TeacherSubjectRepository import TeacherSubjectRepository
from APP.Utils.Security.AuthorizationService import AuthorizationService

router = APIRouter(prefix="/api/teachers", tags=["teachers"], dependencies=[Depends(getCurrentUser)])


class CourseAssignmentRequest(BaseModel):
    courseCodes: list[str] = Field(default_factory=list)


class SubjectAssignmentRequest(BaseModel):
    subjectIds: list[int] = Field(default_factory=list)


def getTeacherService(session: Session = Depends(getDbSession)) -> TeacherService:
    return TeacherService(
        session,
        TeacherRepository(session),
        CourseRepository(session),
        SubjectRepository(session),
        TeacherCourseRepository(session),
        TeacherSubjectRepository(session),
    )


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[TeacherDTO])
def getTeachers(
    search: str | None = Query(default=None),
    sortBy: str | None = Query(default=None),
    sortDir: str = Query(default="asc"),
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[TeacherDTO]:
    teachers = teacherService.getAllTeachers(search=search, sortBy=sortBy, sortDir=sortDir)
    return filterTeachers(currentUser, teachers, authorizationService)


@router.get("/page", response_model=PageResponse[TeacherDTO])
def getTeachersPage(
    search: str | None = Query(default=None),
    sortBy: str | None = Query(default=None),
    sortDir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    pageSize: int = Query(default=25, ge=1, le=100),
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> PageResponse[TeacherDTO]:
    teachers = teacherService.getAllTeachers(search=search, sortBy=sortBy, sortDir=sortDir)
    return paginateItems(filterTeachers(currentUser, teachers, authorizationService), page, pageSize)


@router.get("/{teacherId}", response_model=TeacherDTO)
def getTeacher(
    teacherId: int,
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> TeacherDTO:
    teacher = teacherService.findTeacher(teacherId)
    authorizationService.ensureTeacherAccess(currentUser, teacher)
    return teacherService.toDto(teacher)


@router.post("", response_model=TeacherDTO, status_code=status.HTTP_201_CREATED)
def createTeacher(
    request: TeacherWriteRequest,
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> TeacherDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can create teachers")
    return teacherService.createTeacher(request)


@router.put("/{teacherId}", response_model=TeacherDTO)
def updateTeacher(
    teacherId: int,
    request: TeacherWriteRequest,
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> TeacherDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can update teachers")
    return teacherService.updateTeacher(teacherId, request)


@router.put("/{teacherId}/courses", response_model=TeacherDTO)
def replaceTeacherCourses(
    teacherId: int,
    request: CourseAssignmentRequest,
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> TeacherDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can manage teacher course assignments")
    return teacherService.replaceCourses(teacherId, request.courseCodes)


@router.put("/{teacherId}/subjects", response_model=TeacherDTO)
def replaceTeacherSubjects(
    teacherId: int,
    request: SubjectAssignmentRequest,
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> TeacherDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can manage teacher subject assignments")
    return teacherService.replaceSubjects(teacherId, request.subjectIds)


@router.delete("/{teacherId}", status_code=status.HTTP_204_NO_CONTENT)
def deleteTeacher(
    teacherId: int,
    currentUser=Depends(getCurrentUser),
    teacherService: TeacherService = Depends(getTeacherService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can delete teachers")
    teacherService.deleteTeacher(teacherId)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def filterTeachers(currentUser, teachers: list[TeacherDTO], authorizationService: AuthorizationService) -> list[TeacherDTO]:
    if authorizationService.isAdminOrStaff(currentUser):
        return teachers
    if authorizationService.isTeacher(currentUser):
        currentTeacher = authorizationService.requireCurrentTeacher(currentUser)
        return [teacher for teacher in teachers if teacher.teacherId == currentTeacher.teacherId]
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only staff, admins, or the owning teacher can view teacher records")

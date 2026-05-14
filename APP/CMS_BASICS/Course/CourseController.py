from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from APP.Utils.Config.SecurityConfig import getCurrentUser
from APP.CMS_BASICS.Course.CourseDTO import CourseDTO, CourseWriteRequest
from APP.CMS_BASICS.Course.CourseRepository import CourseRepository
from APP.CMS_BASICS.Course.CourseService import CourseService
from APP.Utils.Database.DatabaseConfig import getDbSession
from APP.Utils.Security.AuthorizationService import AuthorizationService

router = APIRouter(prefix="/api/courses", tags=["courses"], dependencies=[Depends(getCurrentUser)])


def getCourseService(session: Session = Depends(getDbSession)) -> CourseService:
    return CourseService(session, CourseRepository(session))


def getAuthorizationService(session: Session = Depends(getDbSession)) -> AuthorizationService:
    return AuthorizationService(session)


@router.get("", response_model=list[CourseDTO])
def getCourses(
    currentUser=Depends(getCurrentUser),
    courseService: CourseService = Depends(getCourseService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> list[CourseDTO]:
    courses = courseService.getAllCourses()
    if authorizationService.isAdminOrStaff(currentUser):
        return courses
    if authorizationService.isTeacher(currentUser):
        return [course for course in courses if authorizationService.canAccessCourse(currentUser, course.courseCode)]
    if authorizationService.isStudent(currentUser):
        currentStudent = authorizationService.requireCurrentStudent(currentUser)
        return [course for course in courses if course.courseCode == currentStudent.courseCode]
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")


@router.get("/{courseCode}", response_model=CourseDTO)
def getCourse(
    courseCode: str,
    currentUser=Depends(getCurrentUser),
    courseService: CourseService = Depends(getCourseService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> CourseDTO:
    if not authorizationService.canAccessCourse(currentUser, courseCode):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access is denied")
    return courseService.getCourse(courseCode)


@router.post("", response_model=CourseDTO, status_code=status.HTTP_201_CREATED)
def createCourse(
    request: CourseWriteRequest,
    currentUser=Depends(getCurrentUser),
    courseService: CourseService = Depends(getCourseService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> CourseDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can create courses")
    return courseService.createCourse(request)


@router.put("/{courseCode}", response_model=CourseDTO)
def updateCourse(
    courseCode: str,
    request: CourseWriteRequest,
    currentUser=Depends(getCurrentUser),
    courseService: CourseService = Depends(getCourseService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> CourseDTO:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can update courses")
    return courseService.updateCourse(courseCode, request)


@router.delete("/{courseCode}", status_code=status.HTTP_204_NO_CONTENT)
def deleteCourse(
    courseCode: str,
    currentUser=Depends(getCurrentUser),
    courseService: CourseService = Depends(getCourseService),
    authorizationService: AuthorizationService = Depends(getAuthorizationService),
) -> Response:
    authorizationService.ensureAdminOrStaff(currentUser, "Only staff or admins can delete courses")
    courseService.deleteCourse(courseCode)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
